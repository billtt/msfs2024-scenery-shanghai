"""Create a small set of Blender shot lists from the placed SDK files.
The procedural ground is reference scenery only. No ground texture is shipped.
"""

import argparse
import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import shapely as s
from PIL import Image, ImageDraw

from shanghai.geo import ll, xy
from shanghai.sdk import LIB, guid, partition_scene, read

# centre, horizontal camera offset (east, north), altitude, look-at height, lens mm
SHOTS = {
    "pvg-village": (ll([26582, -4696]), (-99, -121), 69, 7, 37),
    "sha-north": (ll([-15149, -2758]), (-41, 750), 271, 14, 36),
    "sha-south": (ll([-14361, -11820]), (45, -674), 245, 16, 38),
    "pvg-north": (ll([26573, -4847]), (-220, 648), 216, 12, 37),
    "pvg-south": (ll([30141, -17356]), (214, -613), 222, 12, 37),
    "soho": (ll([-13595, -2895]), (245, -316), 210, 16, 33),
    "soho-low": (ll([-13595, -2895]), (-200, -181), 75, 15, 31),
    "hub": (ll([-17054, -6096]), (285, 124), 149, 17, 34),
    "hongqiao": (ll([-17106, -6054]), (425, -288), 267, 17, 29),
    "tianjie": (ll([-17265, -6214]), (-285, -155), 177, 16, 32),
    "sofitel": (ll([-17937, -5222]), (-17, 232), 144, 12, 33),
    "cargo": (ll([27126, -13082]), (271, -416), 246, 12, 32),
    "depot": (ll([27024, -11787]), (226, -235), 162, 12, 36),
    "east": (ll([27685, -14158]), (358, -376), 309, 13, 29),
    "freight": (ll([26790, -10962]), (215, -229), 164, 10, 33),
    "ftz": (ll([27063, -12747]), (409, 90), 230, 15, 32),
    "atour": (ll([24428, -11200]), (99, -144), 81, 8, 35),
    "theatre": (ll([1035, 395]), (-104, -114), 63, 15, 35),
    "ascott": (ll([156, 532]), (142, -175), 107, 48, 35),
    "sign": (ll([169, 530]), (39, -55), 96, 86, 55),
    "ascott-back": (ll([161, 525]), (-148, 168), 106, 43, 36),
    "lions": (ll([172, 227]), (74, -214), 120, 42, 36),
    "sunac": (ll([62, 542]), (125, -128), 120, 41, 35),
    "ming": (ll([39, 398]), (-94, -225), 208, 44, 29),
    "lester": (ll([309, 299]), (-53, -89), 47, 12, 36),
    "aia": (ll([1029, 435]), (-259, -248), 180, 79, 30),
    "centre": (ll([798, 542]), (-220, -480), 250, 148, 27),
    "raffles": (ll([1230, 519]), (104, 495), 278, 116, 31),
    "bund": (ll([390, 482]), (390, -570), 362, 45, 31),
    "bund-sky": (ll([894, 508]), (361, -790), 352, 75, 35),
    "putuo": ([121.4228, 31.255], (271, -435), 294, 27, 36),
    "pudong": ([121.5134, 31.217], (-360, -540), 390, 17, 38),
    "baodi": ([121.50697, 31.26310], (153, -291), 161, 38, 39),
    "ruihua": ([121.444656, 31.216014], (-89, -127), 85, 16, 42),
    "yangpu": ([121.515, 31.275], (-286, -590), 390, 16, 43),
    "hongkou": ([121.487, 31.267], (446, -504), 297, 38, 42),
    "north": ([121.445, 31.261], (290, -391), 224, 30, 46),
    "gascogne": ([121.44842, 31.21674], (120, -137), 97, 23, 46),
    "yangtze": ([121.47183, 31.23542], (53, -67), 84, 15, 38),
    "cozy": ([121.46538, 31.22348], (108, -14), 96, 8, 42),
    "quay": ([121.47893, 31.24526], (148, -122), 170, 22, 38),
    "marine": ([121.50664, 31.24075], (-43, -195), 205, 62, 35),
    "lilong": ([121.452186, 31.213093], (167, -264), 240, 10, 38),
    "puxi": ([121.449, 31.205], (-369, -444), 315, 30, 42),
}
GROUND = {
    "residential": "#7e8273",
    "water": "#364f55",
    "grass": "#567047",
    "forest": "#324d34",
    "park": "#486443",
    "campus": "#89867a",
    "industrial": "#79776e",
    "commercial": "#87847e",
    "pitch": "#608162",
    "retail": "#999487",
    "railway": "#6c6053",
    "construction": "#998877",
    "parking": "#6e6f6a",
    "basin": "#425962",
}
ROADS = {
    "motorway": 14,
    "trunk": 12,
    "primary": 10,
    "secondary": 9,
    "tertiary": 7,
    "residential": 5,
    "unclassified": 4,
}


def placement_rows(folder, models):
    paths = [p for p in partition_scene(folder) if p.name.startswith("sh24_buildings_")]
    keys = {guid(m["key"]): j for j, m in enumerate(models)}
    results = []
    for path in sorted(paths):
        for x in ET.parse(path).getroot():
            lon, lat = map(float, (x.get("lon"), x.get("lat")))
            lib = x.find("LibraryObject")
            results.append(
                (
                    lon,
                    lat,
                    keys[lib.get("name")],
                    float(lib.get("scale")),
                    -math.radians(float(x.get("heading"))),
                )
            )
    r = np.array(results)
    r[:, :2] = xy(r[:, :2])
    return r


def context_trees(path, c, width, context):
    # Preview-only canopies based on the August vegetation mask and OSM verges.
    # Deliberately not exported into the add-on (MSFS supplies its own vegetation).
    import pyproj
    import rasterio

    from shanghai.extract import load

    rng = np.random.default_rng(2026)
    zone, roads = context
    z, k, _ = zone
    r, t = roads
    half = min(870, width * 0.49)
    extent = s.box(*(c - half), *(c + half))
    folder = Path("cache/air") if c[0] < -13500 or c[0] > 15000 or c[1] < -14100 else Path("cache")
    with rasterio.open(next(folder.glob("S2B*SCL.tif"))) as src:
        local = rng.uniform(-half, half, (int(half * half / 21), 2))
        x, y = pyproj.Transformer.from_crs(4326, 32651, always_xy=True).transform(*ll(local + c).T)
        u, v = (~src.transform) * (x, y)
        veg = src.read(1)[v.astype(int), u.astype(int)] == 4
        for q in z[s.intersects(z, extent) & np.isin(k, ["park", "forest", "grass"])]:
            veg |= s.contains_xy(q, local[:, 0] + c[0], local[:, 1] + c[1])
        points = [local[veg]]
    for idx in np.where(s.intersects(r, extent))[0]:
        if t[idx] in ["trunk", "motorway"] or t[idx].endswith("link"):
            continue
        for side in [-1, 1]:
            verge = r[idx].offset_curve(side * (0.5 * ROADS.get(t[idx], 4) + 3))
            if verge.length < 12:
                continue
            pts = s.get_coordinates(s.line_interpolate_point(verge, np.arange(5, verge.length, 12))) - c
            pts = pts[np.max(abs(pts), axis=1) < half]
            points.append(pts + rng.normal(0, 0.64, pts.shape))
    loc = np.concatenate(points)
    from shanghai.sources import inside

    footprints = load("enriched")[3]
    select = footprints[s.intersects(footprints, extent)]
    water = z[s.intersects(z, extent) & np.isin(k, ["water", "pitch"])]
    keep = ~inside(s.points(loc + c), np.concatenate([s.buffer(select, 2), water]))
    np.save(path / "canopy.npy", loc[keep])


def ground(path, c, width, context):
    size = 6144
    mpp = width / size
    im = Image.new("RGB", (size, size), "#797965")
    draw = ImageDraw.Draw(im)

    def pts(p):
        return (
            ((np.array(p.coords) - c) * [1 / mpp, -1 / mpp] + size / 2).round().astype(int).ravel().tolist()
        )

    extent = s.box(*(c - width / 2), *(c + width / 2))
    if context:
        (z, k, _), (r, t) = context
        ids = np.where(s.intersects(z, extent))[0]
        for j in ids[np.argsort(-s.area(z[ids]))]:
            if k[j] in GROUND:
                draw.polygon(pts(z[j].exterior), fill=GROUND[k[j]])
                for hole in z[j].interiors:
                    draw.polygon(pts(hole), fill="#777566")
        ids = np.where(s.intersects(r, extent))[0]
        for outer in (True, False):
            for j in ids:
                wd = ROADS.get(t[j], 5)
                draw.line(
                    pts(r[j]),
                    fill="#9d978b" if outer else "#535358",
                    width=max(1, round((wd + outer * 3) / mpp)),
                    joint="curve",
                )
        for j in ids:
            if t[j] in ["motorway", "primary", "secondary"]:
                draw.line(pts(r[j]), fill="#a29b7d", width=max(1, round(0.42 / mpp)))
    im.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project", type=Path)
    ap.add_argument("shots", nargs="*", metavar="SHOT", help=", ".join(SHOTS))
    args = ap.parse_args()
    for key in args.shots:
        if key not in SHOTS:
            ap.error(f"Unknown shot {key}")
    models = read("models.json.gz")
    selected = placement_rows(args.project, models)
    # Hold the city-wide mean photometric coefficient fixed in comparison
    # renders. The window pattern, per-room colours and camera remain identical.
    uses = np.bincount(selected[:, 2].astype(int), minlength=len(models))
    total = 0.0
    for i in np.flatnonzero(uses):
        key = models[i]["key"]
        path = args.project / "PackageSources" / LIB / key / (key + "_LOD00.gltf")
        rgb = json.loads(path.read_bytes())["materials"][0]["emissiveFactor"]
        total += np.dot(rgb, [0.2126, 0.7152, 0.0722]) * uses[i]
    mean_emission = float(total / len(selected))
    context = None
    if Path("cache/zones.pickle").is_file() and Path("cache/roads.pickle").is_file():
        from shanghai.extract import load

        context = (load("zones"), load("roads"))
    for shot in args.shots or SHOTS:
        origin, offset, alt, target, lens = SHOTS[shot]
        center = xy(origin)
        path = Path("cache/views") / (shot + ("-lite" if args.project.name == "lite" else ""))
        path.mkdir(parents=True, exist_ok=True)
        radius = max(900, math.hypot(*offset) * 4)
        ground(path / "ground.png", center, 2 * radius, context)
        if context and Path("cache/enriched.pickle").exists() and list(Path("cache").glob("S2B*SCL.tif")):
            context_trees(path, center, 2 * radius, context)
        relevant = selected[np.linalg.norm(selected[:, :2] - center, axis=1) < radius].copy()
        relevant[:, :2] -= center
        items = []
        for x, y, j, scale, angle in relevant:
            mod = models[int(j)]
            dim = np.array(mod["dims"]) * scale
            dist = math.dist([x, y, dim[2] * 0.5], [*offset, alt])
            rel = np.linalg.norm(dim) / dist * lens / 22
            lod = 0 if rel >= 0.17 else 1 if rel >= 0.032 else 2
            items.append((mod["key"], lod, x, y, angle, scale))
        print(shot, len(items))
        (path / "view.json").write_text(
            json.dumps(
                dict(
                    lib=str((args.project / "PackageSources" / LIB).resolve()),
                    camera=[*offset, alt],
                    target=[0, 0, target],
                    lens=lens,
                    width=radius * 2,
                    buildings=items,
                    mean_emission=mean_emission,
                )
            )
        )


if __name__ == "__main__":
    main()
