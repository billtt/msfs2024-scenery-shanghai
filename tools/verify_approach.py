"""Check the compiled scenery or an installation against the generated project."""

import collections
import hashlib
import json
import re
import struct
import sys
import uuid
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import shapely as s

from tools.approach import DEST, MAIN, PATCH, VERSION, read_data, select


def rectangles(path, expected, locations):
    rect = path.read_bytes()
    assert struct.unpack_from("<I", rect, 56)[0] == 46
    _, n, start, size = struct.unpack_from("<4I", rect, 76)
    assert n == expected and size == 20 * n
    areas = []
    for flag, x, y, r, t in struct.iter_unpack("<5I", rect[start : start + size]):
        assert flag == 128
        west, east = x * 360 / (3 * 2**28) - 180, r * 360 / (3 * 2**28) - 180
        north, south = 90 - y * 180 / 2**29, 90 - t * 180 / 2**29
        assert not any(west <= a <= east and south <= b <= north for a, b in locations)
        areas.append((west, east, south, north))
    return areas


def verify(root):
    if not __debug__:
        raise RuntimeError("Run without -O to enable verification")
    src = DEST / "PackageSources"
    packages = DEST / "Packages"
    main, patch = MAIN, PATCH
    summary = json.loads((DEST / "Approach.json").read_bytes())
    for k, hint in ((main, "CUSTOM_LOCAL_SCENERY"), (patch, "CUSTOM_POI_PATCH")):
        folder = root / k
        manifest = json.loads((folder / "manifest.json").read_bytes())
        assert manifest["package_order_hint"] == hint and manifest["export_type"] == "Community"
        assert manifest["package_version"] == VERSION
        files = [p for p in folder.rglob("*") if p.is_file()]
        assert {p.relative_to(folder) for p in files} == {
            p.relative_to(packages / k) for p in (packages / k).rglob("*") if p.is_file()
        }
        for p in files:
            assert (
                hashlib.sha256(p.read_bytes()).digest()
                == hashlib.sha256((packages / k / p.relative_to(folder)).read_bytes()).digest()
            )
        layout = json.loads((folder / "layout.json").read_bytes())["content"]
        assert len(layout) + 2 == len(files)
        for row in layout:
            assert (folder / row["path"]).stat().st_size == row["size"] > 0
        print(k, manifest["title"], len(files), "files", sum(p.stat().st_size for p in files), "bytes")

    base = root / main / "scenery/billtt/sh24"
    lib = (base / "sh24_s20_models.BGL").read_bytes()
    prefix = uuid.UUID("8175529D-FB41-8DF4-B297-24A400000000").bytes_le[:12]
    models = set()
    total = 0
    actual_ids = []
    flags = [
        uuid.UUID(v).bytes_le + bytes.fromhex("0100000001")
        for v in (
            "5C1A2387-1F07-47DF-A569-962CF6258E55",
            "F3C2635D-9F2F-458F-8663-90B3837BED09",
            "F78A3074-8AD5-4B8B-92C4-C1C948BB7AA5",
        )
    ]

    def check_auto(b):
        assert b[:4] == bytes.fromhex("01029219") and all(f in b for f in flags)

    for f in (src / "scene").glob("*.xml"):
        b = (base / f.with_suffix(".bgl").name).read_bytes()
        if "exclude" in f.name:
            check_auto(b)
            continue
        objects = ET.parse(f).getroot()
        expected = collections.Counter(
            (
                uuid.UUID(o.get("instanceId")).bytes_le,
                uuid.UUID(o.find("LibraryObject").get("name")).bytes_le,
            )
            for o in objects
        )
        actual = collections.Counter(
            (b[p : p + 16], b[p + 44 : p + 60])
            for hit in re.finditer(re.escape(prefix), b)
            for p in [hit.start()]
        )
        assert actual == expected, f
        actual_ids.extend(int(o.get("instanceId")[-9:-1], 16) - 1 for o in objects)
        models.update(m for i, m in actual)
        total += len(objects)
    assert total == summary["placements"] == 11481 and all(m in lib for m in models)
    assert len(list(base.glob("*.bgl"))) == summary["scene_files"] + 1
    print(total, "verified placements and", len(models), "referenced models")
    poi = root / patch / "scenery/billtt/sh24poi"
    check_auto((poi / "sh24_samscene_autogen.bgl").read_bytes())
    all_locs = []
    focus_ids = set()
    for f in (src / "scene").glob("sh24_buildings_*.xml"):
        key = f.stem.split("_")[-1]
        objs = ET.parse(f).getroot()
        all_locs.extend((float(o.get("lon")), float(o.get("lat"))) for o in objs)
        if key.isdigit():
            continue
        folder = Path("SH24-Full") / ("Optional" if key == "raffles" else "PackageSources/scene")
        assert f.read_bytes() == (folder / f.name).read_bytes()
        focus_ids.update(o.get("instanceId") for o in objs)
    assert len(focus_ids) == 50 and len(all_locs) == total

    assert len(models) == summary["models"]
    ids, report = select(dict(np.load("data/sites.npz")), read_data("models"))
    assert sorted(actual_ids) == ids.tolist()
    assert all(summary[k] == v for k, v in report.items())
    masks = [
        s.Polygon([(float(v.get("lon")), float(v.get("lat"))) for v in p.findall("Vertex")])
        for f in (src / "scene").glob("*exclude*.xml")
        for p in ET.parse(f).getroot()
    ]
    assert len(masks) == summary["masks"] and s.is_valid(masks).all()
    covered = s.STRtree(masks).query(s.points(all_locs), predicate="intersects")[0]
    assert len(np.unique(covered)) == len(set(all_locs)) == total
    areas = rectangles(poi / "sh24_samscene_poi.bgl", 8, all_locs)
    rectangles(poi / "sh24_samscene_focus.bgl", 9, all_locs)
    for a, b in (
        (121.4949944, 31.2420028),
        (121.4972389, 31.2388500),
        (121.5013806, 31.2372222),
        (121.501, 31.2355),
        (121.5027778, 31.2366694),
    ):
        assert any(w <= a <= e and south <= b <= n for w, e, south, n in areas)
    print("Verified all 50 custom placements, building mask coverage and 17 library exclusions.")


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else DEST / "Packages")
