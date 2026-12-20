"""Build the approach-priority Community variant from the 0.2.0 Full SDK project."""

import gzip
import json
import shutil
import uuid
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import shapely as s

VERSION = "0.3.0"
SRC = Path("SH24-Full")
DEST = Path("build/Approach")
MAIN = "billtt-scenery-shanghai-s20"
PATCH = "billtt-shanghai-samscene-poi-patch"
LIB = "sh24_s20_models"
ORIGIN = np.array([121.49, 31.25])
SCALE = np.array([95253.9, 110873.8])


def read_data(name):
    with gzip.open(f"data/{name}.json.gz") as f:
        return json.load(f)


def xml(path, tree):
    ET.indent(tree, space="  ")
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(tree).write(path, encoding="utf-8", xml_declaration=True)


def allocate(xy, distances, dims, ids, count):
    """Distribute a fixed budget over 500 m cells, then rank roofs locally."""
    cells, index = np.unique(np.floor(xy / 500), axis=0, return_inverse=True)
    index = index.ravel()
    weights = 0.07 + 0.93 * np.exp(-distances / 4500)
    low, high = 0.0, 1 / 0.07
    for _ in range(50):
        mid = (low + high) / 2
        if np.minimum(mid * weights, 1).sum() < count:
            low = mid
        else:
            high = mid
    expected = np.bincount(index, weights=np.minimum(low * weights, 1))
    quota = expected.astype(int)
    # Largest remainders, stable tie-break in geographic cell order.
    order = np.argsort(quota - expected, kind="stable")
    quota[order[: count - quota.sum()]] += 1
    width, depth, height = dims.T
    rank = height * (width * depth) ** 0.25
    order = np.lexsort((ids, -rank, index))
    starts = np.cumsum(np.bincount(index)) - np.bincount(index)
    local_rank = np.arange(len(order)) - starts[index[order]]
    return order[local_rank < quota[index[order]]]


def select(data, models):
    # Instance IDs use one-based site numbers. Never reintroduce a site
    # removed in the last compatibility pass, even in a runway corridor.
    ids = np.array(read_data("approach-base")) - 1
    assert len(ids) == 22963 and (np.diff(ids) > 0).all()
    assert ids[0] >= 0 and ids[-1] < len(data["center"])
    xy = data["center"][ids]
    refs = data["model"][ids]
    dims = np.array([m["dims"] for m in models])[refs] * data["scale"][ids, None]
    custom = data["group"][ids] != 0
    outlines = np.array(["rings" in m for m in models])[refs]
    highrise = dims[:, 2] >= 90
    assert custom.sum() == np.count_nonzero(data["group"]) == 50
    airports = read_data("boundary")["airports"]
    zones = {key: s.from_geojson(ap["zone"]) for key, ap in airports.items()}
    distance = s.distance(s.points(xy), s.union_all(list(zones.values())))
    keep = custom | outlines | highrise | (distance == 0)
    candidates = np.flatnonzero(~keep)
    budget = len(ids) // 2 - keep.sum()
    assert 0 < budget < len(candidates)
    chosen = allocate(xy[candidates], distance[candidates], dims[candidates], ids[candidates], budget)
    keep[candidates[chosen]] = True
    assert keep.sum() == len(ids) // 2

    def counts(mask):
        return [int(mask.sum()), int((mask & keep).sum())]

    bands = [0, 3000, 7000, 12000, np.inf]
    report = dict(
        baseline=len(ids),
        placements=int(keep.sum()),
        focus=int(custom.sum()),
        outlines=counts(outlines),
        height_90m=counts(highrise),
        airports={k: counts(s.intersects_xy(g, *xy.T)) for k, g in zones.items()},
        outside_m={f"{a}-{b}": counts((distance > a) & (distance <= b)) for a, b in zip(bands, bands[1:])},
    )
    return ids[keep], report


def place(scene, ids):
    wanted = set(ids)
    for folder in [SRC / "PackageSources/scene", SRC / "Optional"]:
        for f in sorted(folder.glob("sh24_buildings_*.xml")):
            root = ET.parse(f).getroot()
            chosen = []
            for obj in root:
                idx = int(obj.get("instanceId")[-9:-1], 16) - 1
                if idx in wanted:
                    chosen.append(obj)
                    wanted.remove(idx)
            if not f.stem.split("_")[-1].isdigit():
                assert len(chosen) == len(root)
                mask = f.with_name(f.name.replace("buildings", "exclude"))
                for item in (f, mask):
                    shutil.copyfile(item, scene / item.name)
            elif chosen:
                root[:] = chosen
                xml(scene / f.name, root)
    assert not wanted, sorted(wanted)[:10]


def parts(g):
    if g.is_empty or g.area < 0.5:
        return
    if g.geom_type != "Polygon":
        for sub in g.geoms:
            yield from parts(sub)
        return
    if not g.interiors and len(g.exterior.coords) < 400:
        yield s.orient_polygons(g, exterior_cw=True)
        return
    a, b, c, d = g.bounds
    if c - a > d - b:
        half = (a + c) / 2
        pieces = s.box(a - 1, b - 1, half, d + 1), s.box(half, b - 1, c + 1, d + 1)
    else:
        half = (b + d) / 2
        pieces = s.box(a - 1, b - 1, c + 1, half), s.box(a - 1, half, c + 1, d + 1)
    for box in pieces:
        yield from parts(g.intersection(box))


def clip_masks(scene, data, models, ids):
    centers, refs = data["center"], data["model"]
    stats = json.loads(Path("data/stats.json").read_bytes())
    sel = ids[data["group"][ids] == 0]
    cx, cy = centers[sel].T
    dim = np.array([m["dims"][:2] for m in models])[refs[sel]] * data["scale"][sel, None]
    theta = data["angle"][sel].astype(float)
    ux, uy = np.cos(theta), np.sin(theta)
    width, depth = (dim / 2 + 10).T
    corners = np.array(
        [
            np.stack([cx + i * ux * width - j * uy * depth, cy + i * uy * width + j * ux * depth], axis=1)
            for i, j in ((-1, -1), (-1, 1), (1, 1), (1, -1))
        ]
    ).transpose(1, 0, 2)
    boxes = s.polygons(corners)
    raw = read_data("full")
    base = np.array([s.Polygon(p) for p in raw[: -sum(stats["group_masks"].values())]])
    assert s.is_valid(base).all()
    matches = defaultdict(list)
    for i, j in s.STRtree(boxes).query(base, predicate="intersects").T:
        matches[i].append(j)

    polys = []
    for i, js in matches.items():
        cover = s.simplify(s.union_all(boxes[js]), 2.0)
        polys.extend(parts(s.set_precision(cover.intersection(base[i]), 0.01)))
    points = s.STRtree(s.points(centers[sel]))
    polys = [p for p in polys if p.area >= 50 or len(points.query(p, predicate="intersects"))]
    assert s.is_valid(polys).all()
    covered = s.STRtree(polys).query(s.points(centers[sel]), predicate="intersects")[0]
    assert len(np.unique(covered)) == len(sel), len(sel) - len(np.unique(covered))
    sample = ET.parse(SRC / "PackageSources/scene/sh24_exclude_ming.xml").getroot()[0]
    tiles = defaultdict(lambda: ET.Element("FSData", version="9.0"))
    for j, geom in enumerate(polys):
        x, y = np.floor((np.array(geom.centroid.coords[0]) + 32000) / 4000).astype(int)
        poly = ET.SubElement(tiles[f"{y:02}{x:02}"], "Polygon", sample.attrib)
        for att in sample.findall("Attribute"):
            attr = ET.SubElement(poly, "Attribute", dict(att.attrib))
            if attr.get("name") == "UniqueGUID":
                attr.set(
                    "value",
                    "{" + str(uuid.uuid5(uuid.NAMESPACE_URL, f"billtt:sh24:approach:{j}")).upper() + "}",
                )
        for lon, lat in np.array(geom.exterior.coords[:-1]) / SCALE + ORIGIN:
            ET.SubElement(poly, "Vertex", lat=f"{lat:.9f}", lon=f"{lon:.9f}")
    for key, tree in tiles.items():
        xml(scene / f"sh24_exclude_{key}.xml", tree)


def project_files():
    definitions = DEST / "PackageDefinitions"
    shutil.copytree(SRC / "PackageDefinitions", definitions)
    definition = definitions / (MAIN + ".xml")
    root = ET.parse(definition).getroot()
    root.set("Version", VERSION)
    root.find("ItemSettings/Title").text = "Shanghai S20 | Approach"
    xml(definition, root)
    root.find("ItemSettings/Title").text = "Shanghai | SamScene and custom sites"
    root.find("PackageOrderHint").text = "CUSTOM_POI_PATCH"
    groups = root.find("AssetGroups")
    for ag in list(groups):
        if ag.findtext("Type") != "BGL":
            groups.remove(ag)
        else:
            ag.set("Name", "sh24_samscene_poi")
            ag.find("AssetDir").text = "PackageSources\\poi\\"
            ag.find("OutputDir").text = "scenery\\billtt\\sh24poi\\"
    xml(definitions / (PATCH + ".xml"), root)
    project = ET.parse(SRC / "ShanghaiS20.xml").getroot()
    ET.SubElement(project.find("Packages"), "Package").text = "PackageDefinitions\\" + PATCH + ".xml"
    xml(DEST / "ShanghaiS20.xml", project)

    for name, content in read_data("approach-patch").items():
        assert Path(name).name == name and name.startswith("sh24_samscene_")
        path = DEST / "PackageSources/poi" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode())


def library_files(models, used):
    library = DEST / "PackageSources" / LIB
    original = SRC / "PackageSources" / LIB
    shutil.copytree(original / "texture", library / "texture")
    for ref in used:
        key = models[ref]["key"]
        shutil.copytree(original / key, library / key)
        if "rings" not in models[ref] and not models[ref].get("label"):
            file = library / key / (key + ".xml")
            model = ET.parse(file).getroot()
            for lod, value in zip(model.findall("LODS/LOD"), ("26", "6", "0"), strict=True):
                lod.set("minSize", value)
            xml(file, model)

        for gltf in (library / key).glob("*.gltf"):
            obj = json.loads(gltf.read_bytes())
            assert obj["extensionsUsed"] == ["ASOBO_material_day_night_switch"]
            extension = "ASOBO_material_emissive"
            obj["extensionsUsed"] = [extension]
            obj["materials"][0]["extensions"] = {
                extension: {"emissiveDayMultiplier": 0.0, "emissiveNightMultiplier": 1.5}
            }
            gltf.write_text(json.dumps(obj, separators=(",", ":")), encoding="utf-8")


def main():
    if not (SRC / "ShanghaiS20.xml").exists():
        raise FileNotFoundError("Extract Shanghai-S20-Full-SDK.zip (v0.2.0) in the repository root")
    data = dict(np.load("data/sites.npz"))
    models = read_data("models")
    ids, report = select(data, models)
    print(report, flush=True)
    DEST.mkdir(parents=True, exist_ok=False)
    scene = DEST / "PackageSources/scene"
    scene.mkdir(parents=True)
    place(scene, ids)
    clip_masks(scene, data, models, ids)
    project_files()
    used = np.unique(data["model"][ids])
    library_files(models, used)
    report.update(
        models=len(used),
        scene_files=len(list(scene.glob("*.xml"))),
        masks=sum(len(ET.parse(p).getroot()) for p in scene.glob("sh24_exclude_*.xml")),
    )
    (DEST / "Approach.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
