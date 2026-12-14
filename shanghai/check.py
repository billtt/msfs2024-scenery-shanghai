"""Validate the files as written (not the in-memory generator). No MSFS install required."""

import argparse
import json
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import shapely as s
from PIL import Image

from .geo import xy
from .lighting import tint
from .sdk import (
    AUTOGEN,
    DATA,
    DAY_NIGHT,
    LIB,
    LODS,
    PACKAGE,
    atlas,
    guid,
    location_id,
    partition_scene,
    read,
)
from .spatial import worldspace


def check_gltf(path):
    model = json.loads(path.read_bytes())
    assert model["asset"]["version"] == "2.0"
    assert len(model["meshes"]) == len(model["nodes"]) == len(model["materials"]) == 1
    assert len(model["meshes"][0]["primitives"]) == 1
    mat = model["materials"][0]
    assert mat["emissiveTexture"]["index"] == 1
    assert all(0.0 < x <= 1.0 for x in mat["emissiveFactor"])
    assert mat["name"].startswith("SH24_city_")
    assert DAY_NIGHT in model["extensionsUsed"] and mat["extensions"][DAY_NIGHT]["enabled"] is True
    assert mat["pbrMetallicRoughness"]["metallicRoughnessTexture"]["index"] == 2
    assert mat["occlusionTexture"]["index"] == 2
    assert mat["pbrMetallicRoughness"]["baseColorTexture"]["index"] == 0
    for j, img in enumerate(model["images"]):
        file = path.parent / img["uri"]
        assert file.is_file() and file.name == atlas.FILES[j], file
    data = (path.parent / model["buffers"][0]["uri"]).read_bytes()
    assert len(data) == model["buffers"][0]["byteLength"]
    ac = model["accessors"]
    v = np.frombuffer(data, dtype="<f4", count=ac[0]["count"] * 8).reshape(-1, 8)
    t = np.frombuffer(
        data, dtype="<u2", offset=model["bufferViews"][1]["byteOffset"], count=ac[3]["count"]
    ).reshape(-1, 3)
    assert t.max() < len(v) <= 65535 and t.min() >= 0
    assert np.all(np.isfinite(v)) and (0 <= v[:, 6:]).all() and (v[:, 6:] <= 1).all()
    assert np.allclose(v[:, :3].min(0), ac[0]["min"]) and np.allclose(v[:, :3].max(0), ac[0]["max"])
    assert np.allclose(np.linalg.norm(v[:, 3:6], axis=1), 1.0, atol=1e-5)
    vertices = v[t, :3]
    area = np.cross(vertices[:, 1] - vertices[:, 0], vertices[:, 2] - vertices[:, 0])
    assert (np.einsum("ij,ij->i", area, v[t[:, 0], 3:6]) > 1e-8).all(), path
    assert v[:, 1].min() < 0 < v[:, 1].max()
    return len(v), len(t), v[:, 1].max()


def read_library(folder):
    lib = folder / "PackageSources" / LIB
    lookup = {}
    for xml in lib.glob("*/*.xml"):
        key = xml.stem
        root = ET.parse(xml).getroot()
        id_ = root.get("guid")
        assert id_ == guid(key) and id_ not in lookup
        lods = root.findall("LODS/LOD")
        assert [float(lod.get("minSize")) for lod in lods] == list(LODS)
        result = [check_gltf(xml.parent / lod.get("ModelFile")) for lod in lods]
        assert result[0][0] > result[1][0] > result[2][0] and result[2][0] <= 150
        assert result[0][1] > result[1][1] > result[2][1], key
        lookup[id_] = (key, result)
    for i, file in enumerate(atlas.FILES):
        with Image.open(lib / "texture" / file) as img:
            assert img.size == (2048, 2048)
            if i == 1:
                lights = np.mean(np.asarray(img)[:1536].max(axis=2) > 48)
                assert 0.025 < lights < 0.45
    return lookup


def parse_tiles(folder):
    seen = set()
    masks = []
    instances = []
    slots = []
    building_groups = []
    mask_groups = []
    focus = json.loads((DATA / "focus.json").read_bytes())
    keys = list(focus["groups"])
    for file in partition_scene(folder):
        suffix = file.stem.split("_")[-1]
        group = 0 if suffix.isnumeric() else keys.index(suffix) + 1
        assert (file.parent.name == "Optional") == (suffix in focus["samscene"])
        root = ET.parse(file).getroot()
        assert root.tag == "FSData" and root.get("version") == "9.0"
        for obj in root:
            if obj.tag == "SceneryObject":
                assert file.stem.startswith("sh24_buildings_")
                building_groups.append(group)
                assert [x.tag for x in obj] == ["UseInstancing", "LibraryObject"]
                ref = obj.find("LibraryObject")
                uid = obj.get("instanceId")
                slot = int(uid[-9:-1], 16)
                slots.append(slot - 1)
                assert location_id(slot) == uid
                assert obj.get("snapToGround") == "TRUE" and obj.get("altitudeIsAgl") == "TRUE"
                assert obj.get("imageComplexity") == "VERY_SPARSE" and obj.get("snapToNormal") == "FALSE"
                scale = float(ref.get("scale"))
                heading = float(obj.get("heading"))
                assert 0 < scale <= 2.25 and 0 <= heading <= 360
                instances.append(
                    (float(obj.get("lon")), float(obj.get("lat")), heading, scale, ref.get("name"))
                )
            else:
                assert file.stem.startswith("sh24_exclude_")
                mask_groups.append(group)
                assert obj.tag == "Polygon"
                attrs = {a.get("name"): a.attrib for a in obj.findall("Attribute")}
                assert set(attrs) == {"UniqueGUID", *AUTOGEN}
                for k, v in AUTOGEN.items():
                    assert attrs[k]["value"] == "1" and attrs[k]["guid"] == "{" + v + "}"
                uid = attrs["UniqueGUID"]["value"]
                points = [(float(p.get("lon")), float(p.get("lat"))) for p in obj.findall("Vertex")]
                assert 3 <= len(points) <= 65536
                masks.append(s.Polygon(xy(points)))
            assert uid and len(uid) == 38 and uid not in seen
            seen.add(uid)
    return np.array(masks), instances, np.array(slots), np.array(building_groups), np.array(mask_groups)


def check(folder, mode):
    project = ET.parse(folder / "ShanghaiS20.xml").getroot()
    definition = project.findtext("Packages/Package").replace("\\", "/")
    assert definition == "PackageDefinitions/" + PACKAGE + ".xml"
    package = ET.parse(folder / definition).getroot()
    groups = package.findall("AssetGroups/AssetGroup")
    assert {"ModelLib", "BGL"} <= set(g.findtext("Type") for g in groups)
    for g in groups:
        assert (folder / g.findtext("AssetDir").replace("\\", "/")).is_dir()
    lib = read_library(folder)
    print("Library", len(lib), flush=True)
    masks, records, slots, bg, mg = parse_tiles(folder)
    lon, lat, heading, scale, refs = zip(*records)
    assert set(refs) == set(lib)
    c = xy(np.column_stack([lon, lat]))
    assert len(np.unique(c, axis=0)) == len(c)
    stats = json.loads((DATA / "stats.json").read_text(encoding="utf-8"))
    assert len(c) == stats["placements" if mode == "full" else "lite_placements"]
    assert len(masks) == stats[mode + "_mask_count"]
    assert np.all(s.is_valid(masks)) and np.all(~s.is_ccw(s.get_exterior_ring(masks)))
    bounds = read("boundary.json.gz")
    ring = s.from_geojson(bounds["coverage"])
    hard = s.from_geojson(bounds["protected"])
    s.prepare(ring)
    tree = s.STRtree(hard)
    assert s.within(masks, ring).all()
    assert not tree.query(masks, predicate="intersects").size
    guards = s.from_geojson(bounds["guards"])
    assert not s.STRtree(guards).query(masks[mg == 0], predicate="intersects").size
    for k, g in enumerate(guards, 1):
        assert np.all(s.within(masks[mg == k], g)) and (mg == k).any()
        assert s.STRtree(masks[mg == k]).query(s.points(c[bg == k]), predicate="intersects").shape[1] > 0
    print("Verified mask locations", len(masks), flush=True)
    pts = s.points(c)
    assert np.all(s.within(pts, ring))
    assert not tree.query(pts, predicate="intersects").size
    masks_hit = np.zeros(len(c), bool)
    i, j = s.STRtree(masks).query(pts, predicate="intersects")
    masks_hit[i] = True
    assert np.array_equal(bg[i], mg[j])
    # Compare every position back to the offline snapshot by rounded metre key.
    spec = read("models.json.gz")
    rows = dict(np.load(DATA / "sites.npz"))
    keep = np.flatnonzero(rows["lite"] if mode == "lite" else np.ones(len(rows["model"]), bool))
    assert np.array_equal(np.sort(slots), keep)
    assert np.array_equal(rows["group"][slots], bg)
    selected = rows["model"][keep]
    for model_idx in np.unique(selected):
        model = spec[model_idx]
        libkey = model["key"]
        values = []
        for lod in range(3):
            src = folder / "PackageSources" / LIB / libkey / (libkey + f"_LOD{lod:02}.gltf")
            material = json.loads(src.read_bytes())["materials"][0]
            assert material["name"] == f"SH24_city_{model['light']:02}"
            values.append(material["emissiveFactor"])
        assert values[0] == values[1] == values[2]
        if model["light"] == 0:
            emission = values[0][0]
    for model_idx in np.unique(selected):
        model = spec[model_idx]
        libkey = model["key"]
        mat = folder / "PackageSources" / LIB / libkey / (libkey + "_LOD00.gltf")
        assert np.allclose(
            json.loads(mat.read_bytes())["materials"][0]["emissiveFactor"],
            tint(model["light"], emission),
            atol=0.00002,
        )
    original = rows["center"][keep]
    idx = np.lexsort(original.T)
    actual = np.lexsort(c.round(2).T)
    assert np.allclose(c[actual], original[idx], atol=0.0002, rtol=0)
    assert np.allclose(np.asarray(scale)[actual], rows["scale"][keep][idx], atol=1e-6)
    expected = (-np.rad2deg(rows["angle"][keep].astype(float))) % 360
    assert np.max(np.abs(np.asarray(heading)[actual] - expected[idx])) < 2e-6
    keys = np.array([guid(m["key"]) for m in spec])
    assert np.array_equal(np.asarray(refs)[actual], keys[rows["model"][keep][idx]])
    assert masks_hit.all()
    collisions = worldspace(
        folder,
        spec,
        c[actual],
        -np.deg2rad(np.asarray(heading)[actual]),
        np.asarray(scale)[actual],
        rows["model"][keep][idx],
        ring,
        hard,
    )
    assert not len(collisions), collisions
    generic = bg == 0
    assert not len(
        worldspace(
            folder,
            spec,
            c[generic],
            -np.deg2rad(np.asarray(heading)[generic]),
            np.asarray(scale)[generic],
            rows["model"][slots[generic]],
            ring,
            guards,
        )
    )
    assert set(map(int, json.loads((DATA / "details.json").read_text(encoding="utf-8")))) <= set(
        rows["ids"][keep]
    )

    table = {ref: j for j, ref in enumerate(lib)}
    index = np.array([table[q] for q in refs])
    stats_lod = np.array([[[v, t] for v, t, _ in result] for name, result in lib.values()])
    scaled_heights = np.array([result[0][2] for name, result in lib.values()])[index] * np.asarray(scale)
    summary = dict(
        mode=mode,
        placements=len(c),
        samscene_default=len(c)
        - sum(stats["focus_groups"][k] for k in json.loads((DATA / "focus.json").read_bytes())["samscene"]),
        focus_groups=len(guards),
        paired_focus_masks=int((mg != 0).sum()),
        lighting_profile_counts=np.bincount(np.array([o["light"] for o in spec])[selected]).tolist(),
        models=len(lib),
        models_lod=len(lib) * 3,
        unique_sites=int(sum("rings" in a and guid(a["key"]) in lib for a in spec)),
        osm_shapes=int((rows["ids"][keep] > 0).sum()),
        masks=len(masks),
        keepout_intersections=int(len(collisions)),
        uncovered_pivots=int((~masks_hit).sum()),
        height_sources=Counter(map(int, rows["source"][keep])),
        families=Counter(spec[j]["family"] for j in rows["model"][keep]),
        mean_triangles=stats_lod[index, :, 1].mean(axis=0).round(2).tolist(),
        max_vertices=stats_lod[:, :, 0].max(axis=0).tolist(),
        roof_height_percentiles_m=np.percentile(scaled_heights, [10, 50, 90, 99, 100]).round(1).tolist(),
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("project", type=Path)
    ap.add_argument("--mode", choices=["full", "lite"], default="full")
    ap.add_argument("--report", type=Path)
    args = ap.parse_args()
    result = check(args.project, args.mode)
    if args.report:
        args.report.write_text(json.dumps(result, indent=2) + "\n")
