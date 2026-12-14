"""Replace individual parcels with surveyed or manually shaped low-poly models."""

import json
import math
from pathlib import Path

import numpy as np
import shapely as s
from shapely.affinity import rotate

from .extract import load, save
from .geo import rectangles
from .homesteads import adapt
from .mesh import rect
from .plan import CUSTOM, to_footprint
from .sources import inside

FOCUS = json.loads(Path("data/focus.json").read_text(encoding="utf-8"))
GROUPS = list(FOCUS["groups"])


def box(center, w, d, theta):
    return rotate(s.Polygon(rect(w, d, *center)), theta, origin=tuple(center), use_radians=True)


def schemes():
    geoms, _, ids = load("osm")
    picks = {n: p for p, n in zip(geoms, ids, strict=True)}
    zones, _, names = load("zones")
    lots = {n: p for p, n in zip(zones, names, strict=True) if n}
    output = []
    for j, items in enumerate(FOCUS["features"]):
        info = dict(zip(FOCUS["columns"], items))
        name, src = info["focus"], info["id"]
        raw = picks.get(src)
        if "frame" in info:
            x, y, deg, *sizes = info["frame"]
            center = np.array([x, y])
            a = math.radians(deg)
            if sizes:
                w, d = sizes
                raw = box(center, w, d, a)
            else:
                # Custom axes for skewed campuses with multiple wings.
                pts = s.get_coordinates(rotate(raw, -a, origin=(x, y), use_radians=True))
                w, d = 2 * np.max(np.abs(pts - center), axis=0)
        else:
            centers, ws, ds, bearings = rectangles([raw])
            center, a, w, d = centers[0], bearings[0], ws[0], ds[0]
        if name == "lions":
            raw = picks[src].union(picks[2646815230]).convex_hull
        if name == "raffles":
            raw = s.union_all([picks[k] for k in [src, 38430409, 1461828802]]).buffer(1.2).buffer(-1.2)
        if name == "duty":
            # OSM delineates the site. Two recent colour passes give a much
            # smaller central white roof and four loading aprons.
            raw = s.Point(center).buffer(78, quad_segs=4)
        if name == "oval":
            from shapely.affinity import scale

            raw = rotate(scale(s.Point(center).buffer(1), w / 2, d / 2), a, use_radians=True)
        ring = to_footprint(raw, center, a)
        group = info["group"]
        spec = dict(
            key=f"sh24_{group}_{name}_{j:02}",
            family=info["family"],
            dims=[round(float(z), 3) for z in (w, d, info["height"])],
            floors=info["levels"],
            seed=43100 + j,
            source_id=src,
            focus=name,
            group=group,
            label=info["label"],
            rings=ring,
        )
        output.append((spec, center, a, raw, info["source"]))
    # Hard edges for optional buildings. Ordinary masks stop outside this
    # strip even in the full-density build. Named estates include their courts.
    guards = []
    for group in GROUPS:
        items = [r[3] for r in output if r[0]["group"] == group]
        # The placement anchor of a U-shaped complex may lie in a court.
        # Keep it on the same optional mask as its building.
        items.extend(s.Point(r[1]) for r in output if r[0]["group"] == group)
        estate = {"raffles": "北外滩来福士广场", "lions": "双狮汇大厦", "ming": "名江七星城"}.get(group)
        if estate:
            items.append(lots[estate])
        if group in ("aia", "ascott", "sunac", "centre", "soho"):
            # Use infill of the actual site, not its axis-aligned bounds.
            items.append(s.union_all(items).convex_hull)
        if group == "lester":
            # Include the projecting portico and front stair of the dome.
            c = np.array([309.0, 299.0])
            a = math.radians(-20.5)
            front = c + np.array([math.sin(a), -math.cos(a)]) * 17
            items.append(box(front, 34, 7, a))
        if group == "cargo":
            items += [r[3].buffer(1.61, join_style="mitre") for r in output if r[0]["focus"] == "freight"]
        if group == "aia":
            items.append(rotate(s.Polygon(rect(136, 151, 1027, 439)), 23.8))
        if group == "centre":
            items.append(rotate(s.Polygon(rect(161, 133, 782, 531)), 24.5))
        if group == "cargo":
            items.append(picks[836185304])
        guards.append(s.union_all(items).buffer(3.1, quad_segs=2))
    return output, np.asarray(guards)


def main():
    models, rows, stats, fp = load("plan")
    choices, guards = schemes()
    (hard,) = load("protected")
    if inside(guards, hard, "intersects").any():
        raise ValueError("Focus reservations touch an airport or a landmark")
    srcids = [m["source_id"] for m, *_ in choices] + FOCUS.get("retired_ids", [])
    stats["retired_footprints"] = int(np.isin(rows["ids"], FOCUS.get("retired_ids", [])).sum())
    keep = ~(inside(fp, guards, "intersects") | np.isin(rows["ids"], srcids))
    # The theatre, projects still on the earlier base map and the replacement
    # towers are accounted for exactly once.
    stats["focus_replacements"] = int((~keep).sum())
    kept, remap = np.unique(rows["model"][keep], return_inverse=True)
    models = [models[n] for n in kept]
    r = {key: x[keep].copy() for key, x in rows.items()}
    r["model"] = remap.astype("u2")
    r["group"] = np.zeros(len(remap), np.uint8)
    temp = []
    for spec, center, a, raw, source in choices:
        temp.append(
            dict(
                center=np.round(center, 2),
                angle=a,
                model=len(models),
                scale=1.0,
                source=source,
                ids=spec["source_id"],
                target=spec["dims"][2],
                group=GROUPS.index(spec["group"]) + 1,
            )
        )
        models.append(spec)
    for key, values in r.items():
        r[key] = np.concatenate((values, np.array([row[key] for row in temp], dtype=values.dtype)))
    actual = np.concatenate((fp[keep], [record[3] for record in choices]))
    adapt(models, r, stats, actual)
    used, remap = np.unique(r["model"], return_inverse=True)
    models = [models[i] for i in used]
    r["model"] = remap.astype("u2")
    if inside(actual, hard, "intersects").any():
        raise ValueError("Focus footprint touches protected site")
    if not set(CUSTOM) <= set(r["ids"]):
        raise ValueError("An earlier architectural profile was displaced")
    stats["focus_models"] = len(choices)
    stats["focus_groups"] = dict((g, int(np.sum(r["group"] == j))) for j, g in enumerate(GROUPS, 1))
    stats["footprint_area_km2"] = round(float(s.area(actual).sum() / 1e6), 3)
    print(
        "Replaced",
        stats["focus_replacements"],
        "with",
        stats["focus_models"],
        stats["focus_groups"],
        flush=True,
    )
    save("enriched", models, r, stats, actual, guards)


if __name__ == "__main__":
    main()
