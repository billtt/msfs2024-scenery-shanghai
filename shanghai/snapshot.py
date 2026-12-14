"""Build distributable input for the offline generator, with masks for both densities."""

import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
import shapely as s
from rasterio import features
from rasterio.transform import from_origin
from scipy.ndimage import label, maximum_filter, minimum_filter
from shapely.geometry import shape

from .enrich import GROUPS
from .extract import CACHE, load, save
from .lighting import variants
from .regions import NORTH_BUND
from .sources import inside

DATA = Path("data")


def no_holes(g):
    """MSFS Polygon elements have a single outer ring. Split on interior courtyards."""
    if g.is_empty or g.area < 1.0:
        return
    if g.geom_type in ("MultiPolygon", "GeometryCollection"):
        for p in g.geoms:
            yield from no_holes(p)
    elif g.geom_type == "Polygon":
        if not g.interiors:
            yield g
        else:
            x0, y0, x1, y1 = g.bounds
            centers = s.get_coordinates(s.point_on_surface(s.polygons(s.get_rings(g)[1:])))
            if x1 - x0 > y1 - y0:
                x = float(np.sort(centers[:, 0])[len(centers) // 2])
                boxes = (s.box(x0, y0, x, y1), s.box(x, y0, x1, y1))
            else:
                y = float(np.sort(centers[:, 1])[len(centers) // 2])
                boxes = (s.box(x0, y0, x1, y), s.box(x0, y, x1, y1))
            for b in boxes:
                yield from no_holes(g.intersection(b))


def masks(footprints, centers, ring, hard):
    # Buffer only the roofs we actually supplied. The broad-phase raster grid
    # keeps city-scale dissolution cheap. Clip protected sites again in vector space.
    pix = 5
    tile = 800
    west, south = (np.floor(np.array(ring.bounds[:2]) / tile) - 1).astype(int) * tile
    east, north = (np.ceil(np.array(ring.bounds[2:]) / tile) + 1).astype(int) * tile
    width, height = (east - west) // pix, (north - south) // pix
    transform = from_origin(west, north, pix, pix)
    grid = features.rasterize(
        footprints, out_shape=(height, width), transform=transform, dtype="uint8", all_touched=True
    )
    # Close sub-20 m gaps to avoid many thousand tiny cutouts in a single
    # estate. Keep larger open lots, then cut out all protected sites exactly.
    grid = minimum_filter(maximum_filter(grid, size=9), size=5)
    regions, _ = label(grid == 0)
    counts = np.bincount(regions.ravel())
    grid[counts[regions] < 48] = 1
    del regions
    cells = []
    step = tile // pix
    for y in range(0, height, step):
        for x in range(0, width, step):
            arr = grid[y : y + step, x : x + step]
            if not np.any(arr):
                continue
            offset = from_origin(west + x * pix, north - y * pix, pix, pix)
            for geom, _ in features.shapes(arr, mask=arr, transform=offset):
                cells.append(shape(geom))
    raw = s.simplify(s.make_valid(cells), 5.1)
    raw = s.intersection(raw, ring.buffer(-0.25))
    hard_tree = s.STRtree(hard)
    ij = hard_tree.query(raw, predicate="intersects")
    for a, b in zip(*ij):
        raw[a] = s.difference(raw[a], s.buffer(hard[b], 0.20))
    polygons = np.array([p for g in raw for p in no_holes(g)])
    polygons = s.orient_polygons(polygons, exterior_cw=True)
    # A pivot may be inside a concave courtyard, so check both a point on the
    # roof and the exact position. Do not fill a protected void to force coverage.
    missed = ~inside(s.point_on_surface(footprints), polygons, "intersects")
    if missed.any():
        print("Roof points not covered by raster pass:", missed.sum(), flush=True)
        extras = [p for g in footprints[missed] for p in no_holes(g)]
        polygons = np.append(polygons, s.orient_polygons(extras, exterior_cw=True))
    for pts in (s.centroid(footprints), s.points(centers)):
        missing = ~inside(pts, polygons, "intersects")
        if not missing.any():
            continue
        add = s.buffer(pts[missing], 2.5, quad_segs=1)
        ok = s.within(add, ring.buffer(-0.25)) & ~inside(add, s.buffer(hard, 0.2), "intersects")
        polygons = np.append(polygons, add[ok])
    assert np.all(s.is_valid(polygons))
    assert not np.any(inside(polygons, hard, "intersects"))
    assert np.all(s.within(polygons, ring))
    return polygons


def dumpjson(name, obj):
    payload = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    (DATA / name).write_bytes(gzip.compress(payload, compresslevel=6, mtime=0))


def district_stats(rows, models, ring, airports):
    """Districts intentionally overlap. The placement table is a single union."""

    def brief(index):
        refs = rows["model"][index]
        return dict(
            placements=int(index.sum()),
            lite=int(rows["lite"][index].sum()),
            named=int((rows["group"][index] != 0).sum()),
            individual=int(np.sum(unique[refs])),
            tag_or_published=int(np.isin(rows["source"][index], [2, 3, 5]).sum()),
        )

    unique = np.array(["rings" in m for m in models])
    centers = rows["center"]
    s20 = s.contains_xy(ring, *centers.T)
    districts = {"S20": brief(s20), "NorthBund": brief(s.contains_xy(NORTH_BUND, *centers.T))}
    outside = ~s20
    for key, data in airports.items():
        zone = s.contains_xy(data["zone"], *centers.T)
        approaches = s.dwithin(s.points(centers), data["axes"], 1500)
        districts[key] = dict(
            **brief(zone), outside_s20=int((zone & outside).sum()), approaches_1500=brief(zone & approaches)
        )
    return districts


def clean(polys):
    q = s.get_parts(s.set_precision(polys, 0.01))
    raw = [a for part in q for a in no_holes(part)]
    q = s.orient_polygons(np.array(raw), exterior_cw=True)
    assert np.all(s.get_type_id(q) == 3) and not np.any(s.get_num_interior_rings(q))
    assert np.all(s.is_valid(q))
    return q


def snapshot():
    models, r, stats, footprints, guards = load("enriched")
    (ring,) = load("ring")
    (coverage,) = load("coverage")
    (airports,) = load("airports")
    (hard,) = load("protected")
    from .spatial import worldspace

    s.prepare(coverage)
    city = np.flatnonzero(r["group"] == 0)
    manual = np.flatnonzero(r["group"] > 0)
    protected = np.concatenate((hard, guards))

    def clashes(ix, areas):
        return ix[
            worldspace(
                None,
                models,
                r["center"][ix],
                r["angle"][ix].astype(float),
                r["scale"][ix],
                r["model"][ix],
                coverage,
                areas,
            )
        ]

    if len(clashes(manual, hard)):
        raise ValueError("Manual building enters protected zone")
    for j, guard in enumerate(guards):
        if s.intersects(guard, guards[:j]).any():
            raise ValueError(f"Optional group {GROUPS[j]} overlaps another group's guard")
    touched = set()
    for _ in range(6):
        ix = clashes(city if not touched else np.array(sorted(touched)), protected)
        if not len(ix):
            break
        touched.update(ix.tolist())
        r["scale"][ix] *= 0.96
    else:
        raise ValueError("Unresolved keepout conflicts")
    stats["eave_adjustments"] = len(touched)
    print("Trimmed roofs near sensitive boundaries", sorted(touched), flush=True)
    dims = np.asarray([m["dims"] for m in models])[r["model"]] * r["scale"][:, None]
    unique = np.array(["rings" in m for m in models])[r["model"]]
    lite = unique | (dims[:, 2] >= 16) | (dims[:, 0] * dims[:, 1] >= 225)
    r["lite"] = lite
    stats["geometry_templates"] = sum("rings" not in m for m in models)
    models = variants(models, r)
    stats["materials"] = np.bincount(np.array([m["light"] for m in models])[r["model"]]).tolist()
    stats["districts"] = district_stats(r, models, ring, airports)
    stats["version"] = "0.2.0"
    print("District counts", stats["districts"], flush=True)
    np.savez_compressed(DATA / "sites.npz", **r)
    # Selection.txt only addresses stable site slots and named groups.
    # Surface / height refinements need not invalidate an existing selection.
    identity = hashlib.sha256(
        r["ids"].tobytes() + r["center"].tobytes() + r["group"].tobytes() + ",".join(GROUPS).encode("ascii")
    ).hexdigest()[:16]
    preview_keys = {"e9e64696c0236b1d": "c09a79cacb0d48b8"}
    stats["selection_id"] = preview_keys.get(identity, identity)
    dumpjson("models.json.gz", models)
    dumpjson(
        "boundary.json.gz",
        dict(
            ring=np.array(ring.exterior.coords).round(4).tolist(),
            coverage=s.to_geojson(coverage),
            protected=[s.to_geojson(p) for p in hard],
            guards=[s.to_geojson(p) for p in guards],
            airports={
                k: dict(
                    zone=s.to_geojson(v["zone"]),
                    airfield=s.to_geojson(v["airfield"]),
                    ends=v["ends"].round(3).tolist(),
                )
                for k, v in airports.items()
            },
        ),
    )
    stats["osm_timestamp"] = (
        (CACHE / "shanghai.state.txt").read_text().split("timestamp=")[1].strip().replace(chr(92), "")
    )
    stats["osm_md5"] = hashlib.md5((CACHE / "shanghai.osm.pbf").read_bytes()).hexdigest()
    stats["placements"] = len(footprints)
    stats["lite_placements"] = int(lite.sum())
    stats["models"] = len(models)
    stats["shared_templates"] = int(sum("rings" not in m for m in models))
    stats["lighting_variants"] = stats["shared_templates"] - stats["geometry_templates"]
    stats["unique_models"] = len(models) - stats["shared_templates"]
    stats["keepouts"] = len(hard)
    extras = []
    stats["group_masks"] = {}
    for j, guard in enumerate(guards):
        group = clean(list(no_holes(guard.buffer(-0.52, quad_segs=2))))
        assert s.within(group, guard).all()
        assert inside(s.points(r["center"][r["group"] == j + 1]), group, "intersects").all()
        stats["group_masks"][GROUPS[j]] = len(group)
        extras.append(group)
    centers = r["center"]
    components = s.get_parts(coverage)
    inside_part = np.array([s.contains_xy(p, *centers.T) for p in components])
    assert (inside_part.sum(axis=0) == 1).all()
    for name, index in [("full", np.ones(len(lite), bool)), ("lite", lite)]:
        print("Building masks", name, index.sum(), flush=True)
        all_parts = []
        for part, member in zip(components, inside_part, strict=True):
            take = index & member & (r["group"] == 0)
            cells = masks(footprints[take], centers[take], part, protected)
            all_parts.append(clean(cells))
        city_masks = np.concatenate(all_parts)
        assert not inside(city_masks, guards, "intersects").any()
        polys = np.concatenate([city_masks, *extras])
        assert s.within(polys, coverage).all() and not inside(polys, hard, "intersects").any()
        missed = ~inside(s.points(centers[index]), polys, "intersects")
        if missed.any():
            raise ValueError(f"Unmasked buildings {np.flatnonzero(index)[missed][:15]}")
        save(name + "_masks", polys)
        dumpjson(name + ".json.gz", [np.asarray(p.exterior.coords)[:-1].round(2).tolist() for p in polys])
        stats[name + "_mask_count"] = len(polys)
        stats[name + "_mask_km2"] = round(float(s.area(polys).sum() / 1e6), 3)
        print(name, len(polys), s.get_num_coordinates(polys).sum(), stats[name + "_mask_km2"], flush=True)
    (DATA / "stats.json").write_text(json.dumps(stats, indent=2) + chr(10))


if __name__ == "__main__":
    snapshot()
