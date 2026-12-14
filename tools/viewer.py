"""Bundle the locally generated models, a compact site stream and reference ground.
The HTML runs offline and is intentionally separate from the simulator package.
"""

import argparse
import base64
import gzip
import json
import os
import struct
import subprocess
from pathlib import Path

import numpy as np
import shapely as s
from PIL import Image

from shanghai.geo import ORIGIN, SCALE, ll
from shanghai.sdk import DATA, LIB, atlas, read

SRC = Path("viewer")
BUNDLE = Path("cache/viewer.js")
OUTPUT = Path("dist/Shanghai-S20-Preview.html")


# Left, bottom, right, top, in projected metres (includes both airport areas).
EXTENT = (-23500, -24800, 42036, 16672)


def ground():
    """Small palette-indexed map. WGS84 OSM ground projected onto local metres."""
    from rasterio.features import rasterize
    from rasterio.transform import from_origin

    from shanghai.extract import load

    z, k, n = load("zones")
    roads, t = load("roads")
    (ring,) = load("ring")
    (airports,) = load("airports")
    west, south, east, north = EXTENT
    w, h = 6144, 3888
    trans = from_origin(west, north, (east - west) / w, (north - south) / h)
    colors = {
        "residential": "867f72",
        "industrial": "797976",
        "commercial": "99938a",
        "retail": "898582",
        "campus": "857f77",
        "construction": "998b7e",
        "grass": "586e45",
        "park": "566d48",
        "forest": "435f46",
        "pitch": "728063",
        "water": "385966",
        "basin": "3b5664",
        "airport": "757971",
    }
    shapes = []
    indexes = {name: i + 1 for i, name in enumerate(colors)}
    for i in np.argsort(-s.area(z)):
        if k[i] in indexes:
            shapes.append((z[i], indexes[k[i]]))
    for a, b in zip(roads, t):
        shapes.append((a, 15 if b in ("motorway", "trunk", "primary", "secondary") else 16))
    shapes.append((ring.boundary, 17))
    for air in airports.values():
        for start, end in air["ends"]:
            shapes.append((s.LineString([start, end]).buffer(26, cap_style="flat"), 18))
    array = rasterize(shapes, out_shape=(h, w), transform=trans, dtype="uint8", all_touched=True)
    pal = ["777668", *colors.values(), "777668", "545556", "626261", "b6ab84", "464747"]
    # Include the coastline. The eastern approaches reach tidal water, for
    # which the inland OSM multipolygon extract has no outer ring.
    import rasterio
    import rasterio.transform
    from rasterio.warp import reproject
    from scipy.ndimage import median_filter

    with rasterio.open(next(Path("cache/air").glob("S2A*SCL.tif"))) as src:
        klass = src.read(1)
        rgba = np.zeros((h, w), np.uint8)
        (left, low), (right, high) = ll([[west, south], [east, north]])
        reproject(
            median_filter(klass == 6, size=3).astype(np.uint8),
            rgba,
            src_transform=src.transform,
            src_crs=src.crs,
            dst_crs="EPSG:4326",
            dst_transform=rasterio.transform.from_bounds(left, low, right, high, w, h),
        )
        array[(rgba > 0) & (array == 0)] = indexes["water"]
        reproject(
            median_filter(klass == 4, size=3).astype(np.uint8),
            rgba,
            src_transform=src.transform,
            src_crs=src.crs,
            dst_crs="EPSG:4326",
            dst_transform=rasterio.transform.from_bounds(left, low, right, high, w, h),
        )
        pal.append("6a7759")
        array[(rgba > 0) & (array == 0)] = len(pal) - 1
    # Clip outside the actual map envelope. Blank pixels in the raster
    # cutout beyond the estuary are not land.
    (coverage,) = load("coverage")
    covered = rasterize([coverage], out_shape=(h, w), transform=trans, dtype="uint8")
    array[covered == 0] = len(pal)
    pal.append("12242c")
    im = Image.fromarray(array)
    im.putpalette(bytes.fromhex("".join(pal)))
    im.save(SRC / "context.png", optimize=True, transparency=len(pal) - 1)


def pack(m, folder):
    """Quantise positions in cm, UVs to 1/30000 and normals to 1/10000."""
    binary = bytearray()
    for lod in range(3):
        key = m["key"]
        path = folder / key / (key + f"_LOD{lod:02}.gltf")
        d = json.loads(path.read_bytes())
        buf = (path.parent / d["buffers"][0]["uri"]).read_bytes()
        n = d["accessors"][0]["count"]
        v = np.frombuffer(buf, dtype="<f4", count=n * 8).reshape(-1, 8)
        q = np.rint(v * [100, 100, 100, 10000, 10000, 10000, 30000, 30000])
        assert np.abs(q).max() < 32767
        t = np.frombuffer(
            buf, dtype="<u2", offset=d["bufferViews"][1]["byteOffset"], count=d["accessors"][3]["count"]
        )
        binary += struct.pack("<HH", n, len(t)) + q.astype("<i2").tobytes() + t.tobytes()
    return binary


def encoded(buf):
    return base64.b64encode(buf).decode("ascii")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", type=Path, default=Path("build/full"))
    ap.add_argument("--ground", action="store_true")
    args = ap.parse_args()
    if args.ground or not (SRC / "context.png").exists():
        ground()
    OUTPUT.parent.mkdir(exist_ok=True)
    folder = args.project / "PackageSources" / LIB
    stats = json.loads((DATA / "stats.json").read_bytes())
    focus = json.loads((DATA / "focus.json").read_bytes())
    boundary = read("boundary.json.gz")
    models = read("models.json.gz")
    sites = dict(np.load(DATA / "sites.npz"))
    encoded_sites = np.column_stack(
        [
            sites["center"] * 100,
            sites["angle"] * 20000,
            sites["scale"] * 12000,
            sites["model"],
            sites["source"] + 8 * sites["lite"] + 16 * sites["group"].astype(int),
        ]
    )
    assert np.max(np.abs(encoded_sites)) < 2**31
    data = bytearray(np.rint(encoded_sites).astype("<i4").tobytes())
    for m in models:
        data += pack(m, folder)
    stops = []
    for i, m in enumerate(models):
        if not m.get("detail"):
            continue
        j = np.flatnonzero(sites["model"] == i)[0]
        lon, lat = ll(sites["center"][j])
        w, d, h = m["dims"]
        zoom = max(76, w * 1.5, h * 1.48)
        # Camera offsets in east, altitude, south, look-at height. Views of street
        # elevations were chosen by checking sightlines against nearby roof heights.
        preferred = {
            991827506: (120, 97, 137, 23),
            955410504: (159, 167, 114, 19),
            31352334: (97, 103, -22, 16),
            329944884: (-43, 205, 195, 62),
            989912948: (108, 96, 14, 8),
            990217810: (53, 84, 67, 15),
            990611768: (-89, 85, 127, 16),
            526446046: (70, 125, 84, 36),
            526446382: (60, 106, 71, 31),
            543906964: (24, 156, -135, 45),
            651379112: (122, 148, 44, 43),
            651379300: (-44, 148, -122, 43),
            664462722: (103, 135, 59, 39),
            989911488: (19, 97, -108, 8),
            991827500: (48, 64, 40, 13),
        }
        stop = [lon, lat, *preferred.get(m["source_id"], (0.68 * zoom, 0.87 * zoom, zoom, h * 0.36))]
        stops.append([m["label"], stop])
    from tools.views import SHOTS

    def cam(key):
        loc, (x, y), alt, target, _ = SHOTS[key]
        return [float(loc[0]), float(loc[1]), x, alt, -y, target]

    # Reference views are part of the HTML only. No runtime flight script.
    looks = [
        (
            "虹口 · 北外滩",
            [
                ("bund", "北外滩 · 西段", ""),
                ("sign", "雅诗阁 · 北外滩发光字", "ascott"),
                ("ascott", "雅诗阁与雅遇公寓", "ascott"),
                ("ascott-back", "雅诗阁 · 背面招牌", "ascott"),
                ("lions", "双狮汇", "lions"),
                ("lester", "雷士德工学院", "lester"),
                ("ming", "名江七星城", "ming"),
                ("sunac", "融创外滩188", "sunac"),
                ("centre", "北外滩中心 · 在建", "centre"),
                ("aia", "友邦金融中心 AIA", "aia"),
                ("theatre", "友邦大剧院", "aia"),
                ("raffles", "北外滩来福士", "raffles"),
                ("bund-sky", "北外滩 · 东段", ""),
            ],
        ),
        (
            "虹桥机场 · ZSSS",
            [
                ("soho", "凌空 SOHO · 天会", "soho"),
                ("hub", "虹桥天地", "hub"),
                ("tianjie", "龙湖虹桥天街", "paradise"),
                ("sofitel", "虹桥索菲特", "hongqiao"),
                ("hongqiao", "虹桥商务区", ""),
                ("sha-north", "虹桥 · 北侧沿线", ""),
                ("sha-south", "虹桥 · 南侧沿线", ""),
            ],
        ),
        (
            "浦东机场 · ZSPD",
            [
                ("east", "上海东站 · 在建", "station"),
                ("ftz", "空港自贸中心", "ftz"),
                ("cargo", "日上综合体与周边", "cargo"),
                ("freight", "北区物流库", "cargo"),
                ("depot", "西区双库", "cargo"),
                ("atour", "浦东机场亚朵酒店", "pudong"),
                ("pvg-north", "浦东 · 北侧沿线", ""),
                ("pvg-village", "浦东 · 沿河民居", ""),
                ("pvg-south", "浦东 · 南侧沿线", ""),
            ],
        ),
    ]
    details = [(a, [(k, label, g, cam(k)) for k, label, g in vals]) for a, vals in looks]
    tint = []
    for m in models:
        mat = json.loads((folder / m["key"] / (m["key"] + "_LOD00.gltf")).read_bytes())["materials"][0]
        tint.append(mat["emissiveFactor"])
    meta = dict(
        stops=stops,
        details=details,
        tints=tint,
        selection=stats["selection_id"],
        groups=focus["groups"],
        excluded=focus["samscene"],
        extent=EXTENT,
        airports={
            k: dict(
                zone=np.asarray(s.from_geojson(v["zone"]).exterior.coords).round(1).tolist(), ends=v["ends"]
            )
            for k, v in boundary["airports"].items()
        },
        count=len(sites["model"]),
        lite=int(sites["lite"].sum()),
        scale=SCALE.tolist(),
        origin=ORIGIN.tolist(),
        models=[[m["family"], m.get("label", ""), *m["dims"], m["floors"]] for m in models],
        ring=np.array(boundary["ring"]).round(1).tolist(),
    )
    exe = "cache/node_modules/.bin/esbuild.cmd" if os.name == "nt" else "cache/node_modules/.bin/esbuild"
    subprocess.run(
        [
            exe,
            "viewer/main.js",
            "--bundle",
            "--minify",
            "--target=es2020",
            "--outfile=" + str(BUNDLE),
        ],
        check=True,
    )
    src = (SRC / "index.html").read_text(encoding="utf-8")
    src = src.replace(
        "/* THREE_LICENSE */",
        "/* " + Path("cache/node_modules/three/LICENSE").read_text(encoding="utf-8") + " */",
    )
    src = src.replace(
        "/* META */", json.dumps(meta, separators=(",", ":"), ensure_ascii=False).replace("<", "\\u003c")
    )
    src = src.replace("/* JS */", BUNDLE.read_text(encoding="utf-8").replace("</script", "<\\/script"))
    src = src.replace("@@BINARY@@", encoded(gzip.compress(data, compresslevel=6, mtime=0)))
    for name, p in [
        ("BASE", SRC / "context.png"),
        ("ALBD", folder / "texture" / atlas.FILES[0]),
        ("EMIS", folder / "texture" / atlas.FILES[1]),
    ]:
        src = src.replace("@@" + name + "@@", encoded(p.read_bytes()))
    OUTPUT.write_text(src, encoding="utf-8")
    print("offline city", OUTPUT, OUTPUT.stat().st_size)


if __name__ == "__main__":
    main()
