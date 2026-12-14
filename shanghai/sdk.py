"""MSFS 2024 source project. No simulator or third-party assets needed to generate it."""

import argparse
import gzip
import json
import shutil
import uuid
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np

from . import atlas
from .buildings import generate
from .delivery import prepare
from .geo import ll
from .lighting import tint

DATA = Path("data")
PACKAGE = "billtt-scenery-shanghai-s20"
LIB = "sh24_s20_models"
BASE = Path("build")
NAMESPACE = uuid.UUID("561e9423-b495-4678-90b6-2d56dab82beb")
LODS = (17, 3.2, 0)
XML = '<?xml version="1.0" encoding="UTF-8"?>\n'
AUTOGEN = {
    "ExcludeDetectedBuildings": "5C1A2387-1F07-47DF-A569-962CF6258E55",
    "ExcludeOSMBuildings": "F3C2635D-9F2F-458F-8663-90B3837BED09",
    "ExcludeMSBuildings": "F78A3074-8AD5-4B8B-92C4-C1C948BB7AA5",
}
DAY_NIGHT = "ASOBO_material_day_night_switch"


def read(name):
    with gzip.open(DATA / name, "rt", encoding="utf-8") as fp:
        return json.load(fp)


def guid(s):
    return "{" + str(uuid.uuid5(NAMESPACE, s)).upper() + "}"


def xml(filename, root):
    ET.indent(root, space="  ")
    filename.write_text(XML + ET.tostring(root, encoding="unicode") + "\n", encoding="utf-8")


def project(out, mode):
    lite = mode == "lite"
    d = out / "PackageDefinitions"
    (d / PACKAGE / "ContentInfo").mkdir(parents=True, exist_ok=True)
    thumb = Path("art/Thumbnail.jpg")
    if thumb.exists():
        shutil.copyfile(thumb, d / PACKAGE / "ContentInfo" / "Thumbnail.jpg")
    root = ET.Element(
        "Project",
        Version="2",
        Name="ShanghaiS20",
        FolderName="Packages",
        MetadataFolderName="PackagesMetadata",
    )
    ET.SubElement(root, "OutputDirectory").text = "."
    ET.SubElement(root, "TemporaryOutputDirectory").text = "_PackageInt"
    ET.SubElement(ET.SubElement(root, "Packages"), "Package").text = (
        "PackageDefinitions\\" + PACKAGE + ".xml"
    )
    xml(out / "ShanghaiS20.xml", root)
    pkg = ET.Element("AssetPackage", Version="0.2.0")
    ET.SubElement(pkg, "PackageOrderHint").text = "CUSTOM_LOCAL_SCENERY"
    item = ET.SubElement(pkg, "ItemSettings")
    ET.SubElement(item, "ContentType").text = "SCENERY"
    ET.SubElement(item, "Title").text = "Shanghai S20 | City Buildings" + (" Lite" if lite else "")
    ET.SubElement(item, "Manufacturer")
    ET.SubElement(item, "Creator").text = "billtt"
    flags = ET.SubElement(pkg, "Flags")
    ET.SubElement(flags, "VisibleInStore").text = "false"
    ET.SubElement(flags, "CanBeReferenced").text = "false"
    groups = ET.SubElement(pkg, "AssetGroups")

    def group(key, kind, source, dest):
        el = ET.SubElement(groups, "AssetGroup", Name=key)
        ET.SubElement(el, "Type").text = kind
        ET.SubElement(ET.SubElement(el, "Flags"), "FSXCompatibility").text = "false"
        ET.SubElement(el, "AssetDir").text = source.replace("/", "\\")
        ET.SubElement(el, "OutputDir").text = dest.replace("/", "\\")

    if thumb.exists():
        group(
            "ContentInfo",
            "ContentInfo",
            f"PackageDefinitions/{PACKAGE}/ContentInfo/",
            "ContentInfo/" + PACKAGE + "/",
        )
    group(LIB, "ModelLib", "PackageSources/" + LIB + "/", "scenery/billtt/sh24/")
    group("sh24_s20_scene", "BGL", "PackageSources/scene/", "scenery/billtt/sh24/")
    xml(d / (PACKAGE + ".xml"), pkg)


def export_gltf(folder, name, v, triangles, emission, light=0):
    """Store uncompressed glTF 2.0 input, leaving KTX2/GLB compilation to the SDK."""
    vertices = v.astype("<f4").tobytes()
    indices = triangles.astype("<u2").tobytes()
    buf = vertices + indices
    buf += b"\0" * (-len(buf) % 4)
    (folder / (name + ".bin")).write_bytes(buf)
    mat = {
        "name": f"SH24_city_{light:02}",
        "pbrMetallicRoughness": {
            "baseColorTexture": {"index": 0},
            "metallicRoughnessTexture": {"index": 2},
            "baseColorFactor": [1, 1, 1, 1],
            "metallicFactor": 1,
            "roughnessFactor": 1,
        },
        "occlusionTexture": {"index": 2},
        "emissiveTexture": {"index": 1},
        "emissiveFactor": tint(light, emission),
        "extensions": {DAY_NIGHT: {"enabled": True}},
    }
    gltf = {
        "asset": {"version": "2.0", "generator": "Shanghai S20 city buildings 0.2"},
        "extensionsUsed": [DAY_NIGHT],
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": name, "mesh": 0}],
        "meshes": [
            {
                "name": name,
                "primitives": [
                    {
                        "attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
                        "indices": 3,
                        "material": 0,
                        "mode": 4,
                    }
                ],
            }
        ],
        "materials": [mat],
        "textures": [{"source": i} for i in range(3)],
        "images": [{"uri": "../texture/" + f} for f in atlas.FILES],
        "buffers": [{"byteLength": len(buf), "uri": name + ".bin"}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(vertices), "byteStride": 32, "target": 34962},
            {"buffer": 0, "byteOffset": len(vertices), "byteLength": len(indices), "target": 34963},
        ],
        "accessors": [
            {"bufferView": 0, "byteOffset": off, "componentType": 5126, "count": len(v), "type": typ}
            for off, typ in [(0, "VEC3"), (12, "VEC3"), (24, "VEC2")]
        ]
        + [{"bufferView": 1, "componentType": 5123, "count": triangles.size, "type": "SCALAR"}],
    }
    gltf["accessors"][0].update(min=v[:, :3].min(axis=0).tolist(), max=v[:, :3].max(axis=0).tolist())
    (folder / (name + ".gltf")).write_text(
        json.dumps(gltf, separators=(",", ":"), allow_nan=False), encoding="utf-8"
    )


def library(out, models, emission):
    folder = out / "PackageSources" / LIB
    atlas.build(folder / "texture")
    for m in models:
        key = m["key"]
        root = ET.Element("ModelInfo", guid=guid(key), version="1.1")
        lods = ET.SubElement(root, "LODS")
        modeldir = folder / key
        modeldir.mkdir(parents=True, exist_ok=True)
        for i, sz in enumerate(LODS):
            name = key + f"_LOD{i:02}"
            v, triangles = generate(m, i)
            export_gltf(modeldir, name, v, triangles, emission, m.get("light", 0))
            ET.SubElement(lods, "LOD", minSize=str(sz), ModelFile=name + ".gltf")
        xml(modeldir / (key + ".xml"), root)


def polygon(coords, id_):
    attrs = [("UniqueGUID", "359C73E8-06BE-4FB2-ABCB-EC942F7761D0", "GUID", guid(id_))]
    attrs.extend((k, v, "UINT8", "1") for k, v in AUTOGEN.items())
    lines = ['  <Polygon version="1.1" altitude="0.000000">']
    for name, code, kind, value in attrs:
        lines.append(f'    <Attribute name="{name}" guid="{{{code}}}" type="{kind}" value="{value}"/>')
    for x, y in coords:
        lines.append(f'    <Vertex lat="{y:.9f}" lon="{x:.9f}"/>')
    lines.append("  </Polygon>")
    return "\n".join(lines) + "\n"


def location_id(slot):
    """Opaque v8 UUID with the same one-based location suffix in either density."""
    if not 1 <= slot < 2**32:
        raise ValueError(slot)
    # Custom UUID space. The prefix identifies the dataset, so the PowerShell
    # picker can match rows without shipping a second, large GUID index.
    uid = uuid.uuid5(NAMESPACE, "sh24/building/v2").hex
    return "{" + str(uuid.UUID(hex=uid[:12] + "8" + uid[13:24] + f"{slot:08x}")).upper() + "}"


def partition_scene(folder):
    """Read all authored XML. Optional pairs stay outside the live SDK asset tree."""
    return sorted((folder / "PackageSources" / "scene").glob("*.xml")) + sorted(
        (folder / "Optional").glob("*.xml")
    )


def write_tiles(root, prefix, centers, groups, entry, focus):
    # 4 km cells, plus one switchable XML per named group. The root project
    # itself is the conservative SamScene configuration, even in DevMode.
    tile = ((np.asarray(centers) + 32000) // 4000).astype(int)
    assert np.all((tile >= 0) & (tile < 100))
    code = tile[:, 1] * 100 + tile[:, 0]
    base = root / "PackageSources" / "scene"

    def write(folder, key, indices):
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"sh24_{prefix}_{key}.xml"
        with path.open("w", encoding="utf-8", newline=chr(10)) as fp:
            fp.write(XML + '<FSData version="9.0">' + chr(10))
            for i in indices:
                fp.write(entry(i))
            fp.write("</FSData>" + chr(10))

    ordinary = groups == 0
    for key in np.unique(code[ordinary]):
        write(base, f"{key:04}", np.flatnonzero((code == key) & ordinary))
    for j, group in enumerate(focus["groups"], 1):
        indices = np.flatnonzero(groups == j)
        assert len(indices)
        write(root / "Optional" if group in focus["samscene"] else base, group, indices)


def scene(out, mode, models, rows):
    focus = json.loads((DATA / "focus.json").read_bytes())
    stats = json.loads((DATA / "stats.json").read_bytes())
    keep = rows["lite"] if mode == "lite" else np.ones(len(rows["model"]), bool)
    ix = np.flatnonzero(keep)
    centers = rows["center"][keep]
    geo = ll(centers)
    heading = (-np.rad2deg(rows["angle"][keep].astype("f8"))) % 360
    guids = [guid(m["key"]) for m in models]

    def building(j):
        index = ix[j]
        lon, lat = geo[j]
        obj_id = location_id(int(index) + 1)
        model = guids[rows["model"][index]]
        scale = rows["scale"][index]
        return (
            f'  <SceneryObject instanceId="{obj_id}" lat="{lat:.9f}" lon="{lon:.9f}" alt="0.0" '
            f'pitch="0" bank="0" heading="{heading[j]:.6f}" imageComplexity="VERY_SPARSE" '
            'altitudeIsAgl="TRUE" snapToGround="TRUE" snapToNormal="FALSE">\n'
            f'    <UseInstancing/>\n    <LibraryObject name="{model}" scale="{scale:.7f}"/>\n  </SceneryObject>\n'
        )

    write_tiles(out, "buildings", centers, rows["group"][keep], building, focus)
    masks = read(mode + ".json.gz")
    mask_centers = [np.mean(p, axis=0) for p in masks]
    counts = np.array([stats["group_masks"][key] for key in focus["groups"]])
    mask_groups = np.concatenate(
        (np.zeros(len(masks) - counts.sum(), int), np.repeat(np.arange(1, len(counts) + 1), counts))
    )
    write_tiles(
        out,
        "exclude",
        mask_centers,
        mask_groups,
        lambda i: polygon(ll(masks[i]), f"sh24_mask_{mode}_{i}"),
        focus,
    )


def build(mode, emission=0.86):
    if not 0 < emission <= 1:
        raise ValueError("Emission must be in (0,1].")
    models = read("models.json.gz")
    with np.load(DATA / "sites.npz") as npz:
        rows = dict(npz)
    out = BASE / mode
    if (out / "PackageSources").exists():
        raise FileExistsError(f"{out}/PackageSources exists. Please choose a new output directory.")
    project(out, mode)
    if mode == "lite":
        used = set(rows["model"][rows["lite"]])
        subset = [m for i, m in enumerate(models) if i in used]
    else:
        subset = models
    library(out, subset, emission)
    print(out, len(subset), "models", flush=True)
    scene(out, mode, models, rows)
    print(out, "scene exported", flush=True)
    prepare(out, mode)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["full", "lite", "both"], default="both")
    ap.add_argument("--emission", type=float, default=0.86)
    ap.add_argument("--out", type=Path, default=BASE)
    args = ap.parse_args()
    BASE = args.out
    for mode in ["full", "lite"] if args.mode == "both" else [args.mode]:
        build(mode, args.emission)
