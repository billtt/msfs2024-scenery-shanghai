"""Turn reconciled building observations into a small instanced model catalogue."""

import json
import re
from collections import Counter
from pathlib import Path

import numpy as np
import shapely as s
from scipy.cluster.vq import kmeans2
from scipy.spatial import cKDTree

from .estates import adjusted_heights
from .extract import load, save
from .regions import NORTH_BUND
from .sources import MAJOR, inside, number

# Budget by silhouette. Each prototype stores real dimensions in metres. Variants
# of the same mesh fit arbitrary sites using only a uniform MSFS LibraryObject scale.
BUDGET = dict(
    lane=27,
    garden=26,
    slab_red=38,
    slab_gray=32,
    slab_flat=26,
    point=33,
    tower=41,
    stepped=31,
    office=34,
    campus=26,
    podium=35,
    manuf=29,
    metal=15,
    heritage=13,
    shop=18,
)
FLOOR = dict(
    lane=3.1,
    garden=3.2,
    slab_red=3.0,
    slab_gray=3.0,
    slab_flat=3.1,
    point=3.08,
    tower=3.05,
    stepped=3.12,
    office=3.95,
    campus=3.65,
    podium=4.15,
    manuf=5.0,
    metal=5.2,
    heritage=3.65,
    shop=3.6,
)
CUSTOM = {int(k): v for k, v in json.loads(Path("data/details.json").read_text(encoding="utf-8")).items()}


def assign(audit_only=False):
    mosaic, ids, alt, a, c, w, d, angle, red, blue, tags, level, height, context, district, stats = load(
        "candidates"
    )
    n = len(ids)

    def field(k):
        return np.array([t.get(k, "") for t in tags] + [""] * (n - len(tags)))

    use, roof = field("building"), field("roof:shape")
    vintage = np.zeros(n, bool)
    office_name = np.zeros(n, bool)
    for j, t in enumerate(tags):
        year = number(t.get("start_date", ""))
        vintage[j] = "heritage" in t or "historic" in t or 1750 < year < 1949
        office_name[j] = bool(
            re.search(
                "商务楼|办公楼|商务大厦|金融大厦|写字楼|商务中心|集团大厦|商业大厦|企业大厦|Tower|Plaza",
                t.get("name", ""),
                re.I,
            )
        )
    # Stable but locally coherent colour/roof choices at compound level.
    blocks = np.where(
        district > 0, district, (np.floor(c[:, 0] / 170) * 197 + np.floor(c[:, 1] / 170)).astype(int)
    )
    style = ((blocks * 1664525 + 1013904223) % 4294967296 * 2654435761 % 10007) / 10007
    variant = (np.floor(c[:, 0] * 11) * 139 + np.floor(c[:, 1] * 17) * 191).astype(int) % 103 / 103.0
    compact = a / (w * d)
    res = (context == "residential") | np.isin(
        use, ["residential", "dormitory", "apartments", "house", "terrace"]
    )
    campus = (context == "campus") | np.isin(
        use, ["school", "kindergarten", "college", "university", "hospital"]
    )
    ind = (context == "industrial") | np.isin(
        use, ["industrial", "warehouse", "manufacture", "data_center"]
    )
    business = (
        np.isin(context, ["commercial", "retail"])
        | np.isin(use, ["commercial", "retail", "office", "hotel", "supermarket"])
        | office_name
    )
    homes = np.isin(use, ["house", "detached", "semidetached_house", "terrace"])
    # Estimate unmapped height only from neighbours of similar size. Limit the
    # influence of industrial and super-tall roofs on adjacent small buildings.
    anchors = (alt > 3) & (alt < 150)
    missing = ~anchors
    coords = np.column_stack([c, 130 * np.log(w), 155 * np.log(d)])
    tree = cKDTree(coords[anchors])
    distances, ii = tree.query(coords[missing], k=5)
    raw = np.where(anchors, alt, 0)
    raw[missing] = np.where(
        distances[:, 2] < 400, np.median(alt[anchors][ii], axis=1), np.where(a[missing] > 300, 18, 9)
    )
    source = np.where(anchors, 1, 0).astype(np.int8)
    # Narrow plan types are frequently assigned the height of a nearby tower.
    h = raw + np.clip((raw - 27) * 0.13, 0, 13)
    h = np.where(a < 120, np.minimum(h, 9.8), h)
    h = np.where(a < 190, np.minimum(h, 19.2), h)
    h = np.where(d < 8, np.minimum(h, 12), h)
    h = np.where((d < 10.8) & (a < 450), np.minimum(h, 22), h)
    h = np.where(homes, np.minimum(h, 13), h)
    h = np.where(ind, np.minimum(h, 27), h)
    h = np.where((a > 3900) & (compact > 0.74), np.minimum(h, 35), h)
    h = np.where(
        (d < 15.8) & (w / d > 2.25) & (h < 28) & (h >= 13) & (~business) & (~campus), np.clip(h, 15, 21), h
    )
    # Conservatively cap height when a thin roof fragment is assigned a
    # skyscraper's remote height. Floor/height tags override this prior below.
    h = np.minimum(h, np.minimum(5.2 * d, 3.7 * np.sqrt(a)))
    h = np.where(vintage, np.clip(h, 7.3, 32.85), h)
    h = np.clip(h, 4.5, 150)
    level_valid = (level > 0) & (level < 48)
    # Restrict transfers to nearly parallel members of apartment rows, never shops or campus buildings.
    eligible = res & ~business & ~campus & ~ind & ~vintage & ~homes & (a > 100) & (w < 147) & (d < 53)
    observed = np.where((height > 3) & (height < 155), height, np.where(level_valid, level * 3.05, 0.0))
    if audit_only:
        return (c, w, d, angle, district, alt, eligible, observed, h, ids)
    h, predicted, smoothed = adjusted_heights(c, w, d, angle, district, alt, eligible, observed, h)
    source[predicted] = 4
    stats["row_height_smoothed_candidates"] = int(len(smoothed))
    stats["neighbour_tag_transfers"] = int(len(predicted))
    h[level_valid] = level[level_valid] * np.where(business[level_valid], 3.95, 3.05)
    explicit = (height >= 3) & (height < 180)
    h[explicit] = height[explicit]
    family = np.full(n, "slab_flat", dtype="<U12")
    family[(h < 13.4) & (a < 800)] = "garden"
    family[(h < 14) & (w / d > 1.68) & (d < 12.4)] = "lane"
    family[(h < 27) & (a > 820) & (d > 19)] = "podium"
    family[(h >= 13) & (h < 25) & (w / d >= 1.55) & (d < 19) & (style < 0.75)] = "slab_gray"
    family[(h >= 12.7) & (h < 25) & (w / d >= 1.5) & (d < 19) & (red | (style < 0.28))] = "slab_red"
    family[(h >= 26) & (h < 50)] = "stepped"
    family[(h >= 50) & (w / d >= 1.65)] = "tower"
    family[(h >= 50) & (w / d < 1.65)] = "point"
    family[(~res) & (h > 43) & (d > 24) & (w / d < 1.7) & (compact > 0.87)] = "office"
    family[(~res) & (a > 2450) & (h < 16) & (compact > 0.79)] = "manuf"
    family[campus & (h < 36)] = "campus"
    family[ind & (h < 32)] = "manuf"
    family[blue & ((family == "manuf") | ((h < 16) & (~res) & (a > 320)))] = "metal"
    family[business & (h < 22) & (a < 1120)] = "shop"
    family[business & (h < 33) & (a >= 1120)] = "podium"
    family[(business & ((h >= 33) | ((h >= 22) & (a < 1120)))) | (use == "office") | office_name] = "office"
    # Respect explicit sites and gable tags, even for minority typologies.
    family[(roof == "flat") & np.isin(family, ["slab_gray", "slab_red"])] = "slab_flat"
    family[np.isin(roof, ["gabled", "hipped", "mansard"]) & (h < 26) & (w / d > 1.7) & res] = "slab_red"
    family[vintage] = "heritage"
    bespoke = np.isin(ids, list(CUSTOM))
    for j in np.flatnonzero(bespoke):
        _, family[j], _, lvl, *_ = CUSTOM[ids[j]]
        if lvl:
            level[j] = lvl
    level_valid = (level > 0) & (level < 48)
    pitch = np.array([FLOOR[x] for x in family])
    floors = np.maximum(1, np.rint(h / pitch)).astype(int)
    floors[level_valid] = np.rint(level[level_valid]).astype(int)
    h = floors * pitch
    source[level_valid] = 2
    h[explicit] = height[explicit]
    source[explicit] = 3
    (ports,) = load("airports")
    # Run untagged heights through a local plausibility envelope. In the
    # terminal environs isolated supermarket / warehouse roofs can otherwise
    # inherit the height of a distant city tower. This is a visual prior only.
    near = {}
    on_axis = {}
    caps = np.full(n, 180.0)
    for key, port in ports.items():
        near[key] = s.contains_xy(port["zone"], *c.T)
        ix = np.flatnonzero(near[key])
        distance = s.distance(s.points(c[ix]), port["airfield"])
        corridor = s.distance(s.points(c[ix]), port["axes"])
        on_axis[key] = np.zeros(n, dtype=bool)
        on_axis[key][ix] = corridor < 1500
        local = np.interp(
            distance,
            [0, 800, 2000, 4500, 8000],
            [40, 43, 47, 69, 125] if key == "ZSSS" else [22, 29, 33, 46, 66],
        )
        low = np.interp(distance, [0, 600, 1400, 2400, 4600], [9, 14, 25, 37, 75])
        local = np.minimum(local, low + np.maximum(0, corridor - 240) * 0.066)
        caps[ix] = np.where((ind[ix] | (a[ix] > 12000)) & ~business[ix], np.minimum(local, 24), local)
    tall = (h > caps) & (source <= 1)
    floors[tall] = np.maximum(1, np.floor(caps[tall] / pitch[tall])).astype(int)
    h[tall] = floors[tall] * pitch[tall]
    source[tall] = 6
    stats["airport_height_priors"] = int(tall.sum())
    reclass = tall & (h <= 24) & np.isin(family, ["tower", "point", "stepped", "office"])
    family[reclass] = np.where(a[reclass] > 1700, "manuf", np.where(res[reclass], "slab_flat", "shop"))
    for j in np.flatnonzero(bespoke):
        spec = CUSTOM[ids[j]]
        if len(spec) > 4:
            h[j] = float(spec[4])
            source[j] = 5
    # A few hundred non-rectangular roofs get their own mesh. Prioritise
    # historic fabric and high, clearly mapped offices, then conspicuous courtyards.
    score = np.sqrt(a) * np.minimum(h, 90) ** 0.45 * (1.1 - compact)
    score *= np.where(ids > 0, 1.45, 1.0)
    score *= np.where(family == "office", 1.8, 1.0)
    score *= np.where(vintage, 4.0, 1.0)
    score[bespoke] = 1e7
    score[(~bespoke) & ((w > 275) | (a < 290))] = 0
    unique = bespoke | (vintage & (a > 320))
    urban = s.contains_xy(load("ring")[0], *c.T)
    north = s.contains_xy(NORTH_BUND, *c.T)

    def top(mask, points, budget):
        ix = np.flatnonzero(mask & (points > 0) & ~unique)
        unique[ix[np.argsort(points[ix], kind="stable")[-budget:]]] = True

    top(urban, score, 355)
    # Preserve more non-rectangular footprints close to the two airports,
    # including residential and industrial roofs seen along final approach.
    for key in ("ZSSS", "ZSPD"):
        top(near[key] & on_axis[key], score, 115)
        top(near[key], score, 140)
    top(north, score, 125)
    print("Candidate families", Counter(family.tolist()), "unique", int(unique.sum()), flush=True)
    save(
        "labelled",
        mosaic,
        ids,
        c,
        w,
        d,
        angle,
        h,
        floors,
        family,
        source,
        style,
        variant,
        unique,
        tags,
        stats,
    )


def fit_rectangles(polys, c, w, d, angle, unique):
    """Move poorly filled envelopes toward the main wing, preserving open courts."""
    ratio = np.minimum(1, s.area(polys) / (w * d))
    fit = np.where(ratio > 0.92, 0.985, np.clip(np.sqrt(ratio) + 0.042, 0.58, 0.977))
    fit[unique] = 1
    # The point towers have detached corners. Their occupied area is below
    # the envelope even at full size. Very concave plans need a different centre.
    w = w * fit
    d = d * fit
    poor = (ratio < 0.735) & ~unique
    center = s.get_coordinates(s.centroid(polys[poor]))
    c[poor] = 0.14 * c[poor] + 0.86 * center
    outside = poor & ~s.contains_xy(polys, c[:, 0], c[:, 1])
    c[outside] = s.get_coordinates(s.point_on_surface(polys[outside]))
    return w, d


def to_footprint(poly, c, angle):
    """Store site-specific geometry relative to the MSFS pivot, Y is local north."""
    co, si = np.cos(angle), np.sin(angle)
    mat = np.array([[co, -si], [si, co]])
    p = s.transform(poly, lambda a: (a - c) @ mat)
    p = s.simplify(p, 0.65)
    if not p.is_valid or p.area < 5:
        raise ValueError("Invalid footprint")
    return [
        np.round(np.asarray(r.coords)[:-1], 3).tolist()
        for r in [p.exterior, *p.interiors]
        if r == p.exterior or s.Polygon(r).area > 28
    ]


def indices(points):
    return np.stack(
        [
            np.log(points[:, 0] / points[:, 1]) * 1.25,
            np.log(points[:, 2] / points[:, 1]) * 1.34,
            np.log(points[:, 1]) * 0.68,
        ],
        axis=1,
    )


def cluster(family, w, d, h, floors, style, variant, unique):
    """Learn a bounded library of size archetypes and fit one scale per placement."""
    models = []
    selection = np.zeros(len(w), int)
    scale = np.ones(len(w))
    for name, total in BUDGET.items():
        rows = np.flatnonzero((family == name) & ~unique)
        if len(rows) == 0:
            continue
        dims = np.stack((w[rows], d[rows], h[rows]), axis=1)
        x = indices(dims)
        valid = (dims[:, 0] < 225) & (dims[:, 1] < 130)
        rng = np.random.default_rng(20261209)
        train = x[valid]
        if len(train) > 9500:
            train = train[rng.choice(len(train), 9500, replace=False)]
        count = min(len(train), total)
        centers, _ = kmeans2(train, count, iter=20, minit="++", rng=rng)
        # Choose a real example for each centroid, retaining whole storeys.
        _, near = cKDTree(x).query(centers)
        exemplars = dims[near]
        distances, cand = cKDTree(indices(exemplars)).query(x, k=min(5, count))
        if count == 1:
            cand = cand[:, None]
        sizes = exemplars[cand]
        ratios = dims[:, None, :] / sizes
        # Favour actual height, and prevent expanding over a neighbouring lot.
        free = np.exp(np.sum(np.log(ratios) * np.array([0.32, 0.26, 0.42]), axis=2))
        scales = np.minimum(free, np.minimum(ratios[:, :, 0] * 1.08, ratios[:, :, 1] * 1.08))
        scales = np.clip(scales, 0.44, 2.25)
        error = (
            np.sum(np.log(ratios / scales[:, :, None]) ** 2 * [1.2, 0.85, 1.6], axis=2)
            + 0.08 * np.log(scales) ** 2
        )
        # Near-equivalent choices vary between compounds and occasionally neighbours.
        jitter = np.mod((style[rows, None] + 0.19 * variant[rows, None]) * (cand + 13) * 7.99, 1.0)
        pick = (error + 0.026 * jitter).argmin(axis=1)
        pair = (np.arange(len(rows)), pick)
        selection[rows] = len(models) + cand[pair]
        scale[rows] = scales[pair]
        for j, (ex, actual) in enumerate(zip(exemplars, near)):
            models.append(
                dict(
                    key=f"sh24_{name}_{j:02}",
                    family=name,
                    dims=ex.round(3).tolist(),
                    floors=int(floors[rows[actual]]),
                    seed=1000 + len(models),
                )
            )
    return models, selection, scale


def envelopes(c, w, d, angle):
    dx = w * 0.5
    dy = d * 0.5
    ax = np.column_stack([np.cos(angle) * dx, np.sin(angle) * dx])
    ay = np.column_stack([-np.sin(angle) * dy, np.cos(angle) * dy])
    return s.polygons(np.stack([c - ax - ay, c + ax - ay, c + ax + ay, c - ax + ay], axis=1))


def resolve_conflicts(footprints, ids, source, unique, initial):
    """Independent-set pass. Mapped and measured sites win over fragments."""
    i, j = s.STRtree(footprints).query(footprints, predicate="intersects")
    ii = (i < j) & initial[i] & initial[j]
    i, j = i[ii], j[ii]
    a = s.area(footprints)
    overlap = s.area(s.intersection(footprints[i], footprints[j]))
    bad = overlap > np.maximum(4.5, np.minimum(a[i], a[j]) * 0.115)
    i, j = i[bad], j[bad]
    # Keep strong mapped sites first and solve chains of overlaps without
    # discarding both ends of a chain just because they share a neighbour.
    priority = unique * 100 + (ids > 0) * 20 + (source > 1) * 5 + np.log(a)
    neighbors = {}
    for x, y in zip(i, j):
        neighbors.setdefault(x, []).append(y)
        neighbors.setdefault(y, []).append(x)
    keep = initial.copy()
    for p in sorted(neighbors, key=lambda x: -priority[x]):
        if keep[p]:
            keep[neighbors[p]] = False
    return keep


def place():
    polys, ids, c, w, d, angle, h, floors, family, source, style, variant, unique, tags, stats = load(
        "labelled"
    )
    (ring,) = load("coverage")
    s.prepare(ring)
    (hard,) = load("protected")
    z, k, n = load("zones")
    roads, rt = load("roads")
    w, d = fit_rectangles(polys, c, w, d, angle, unique)
    models, select, scale = cluster(family, w, d, h, floors, style, variant, unique)
    print("Shared prototypes", len(models), flush=True)
    for j in np.flatnonzero(unique):
        key = "sh24_site_%05d" % len(models)
        label, _, detail, _, *_ = CUSTOM.get(
            ids[j], (tags[j].get("name", "") if ids[j] > 0 else "", None, "", 0)
        )
        if detail:
            key = "sh24_" + detail + "_" + str(ids[j])
        select[j] = len(models)
        models.append(
            dict(
                key=key,
                family=str(family[j]),
                dims=[round(float(v), 3) for v in [w[j], d[j], h[j]]],
                floors=int(floors[j]),
                seed=1000 + len(models),
                label=label,
                source_id=int(ids[j]),
                detail=detail,
                rings=to_footprint(polys[j], c[j], angle[j]),
            )
        )
    dims = np.array([p["dims"] for p in models])[select] * scale[:, None]
    # Measure footprints after the uniform fit. Use actual outlines for custom sites.
    footprints = envelopes(c, dims[:, 0], dims[:, 1], angle)
    footprints[unique] = polys[unique]
    allowed = s.within(footprints, ring) & ~inside(footprints, hard, "intersects")
    allowed &= ~inside(footprints, z[np.isin(k, ["water", "basin"])], "intersects")
    # Suppress roof fragments on new arterials. Minor residential streets have
    # inconsistent widths, so only reject if the road centre crosses the core.
    main = np.isin(rt, ["motorway", "motorway_link", "trunk", "trunk_link", "primary", "secondary"])
    buffers = s.buffer(roads[main], np.array([MAJOR[q] * 0.75 for q in rt[main]]), quad_segs=1)
    allowed &= ~inside(footprints, buffers, "intersects")
    allowed &= ~inside(s.points(c), z[np.isin(k, ["railway", "pitch", "cemetery"])])
    allowed &= (dims[:, 0] < 510) & (dims[:, 1] < 255) & (dims[:, 2] < 180) & (dims[:, 1] > 3.3)
    stats["geometric_rejections"] = int((~allowed).sum())
    keep = resolve_conflicts(footprints, ids, source, unique, allowed)
    stats["overlap_rejections"] = int((allowed & ~keep).sum())
    print(
        "KEPT",
        keep.sum(),
        "sites",
        unique[keep].sum(),
        "missing details",
        set(CUSTOM) - set(ids[keep]),
        flush=True,
    )
    stats["footprint_area_km2"] = round(float(s.area(footprints[keep]).sum() / 1e6), 2)
    stats["fit_abs_height_error_pct_p50_p90_p99"] = (
        (100 * np.percentile(abs(dims[keep, 2] / h[keep] - 1), [50, 90, 99])).round(2).tolist()
    )
    print(stats, flush=True)
    used, assignments = np.unique(select[keep], return_inverse=True)
    models = [models[j] for j in used]
    # This is the compact, offline-rebuildable scene. Preserve centres to a cm.
    rows = dict(
        center=np.round(c[keep], 2),
        angle=angle[keep].astype("f4"),
        model=assignments.astype("u2"),
        scale=scale[keep].astype("f4"),
        source=source[keep],
        ids=ids[keep],
        target=h[keep].astype("f4"),
    )
    save("plan", models, rows, stats, footprints[keep])
    print(Counter(family[keep].tolist()), Counter(source[keep].tolist()), flush=True)


if __name__ == "__main__":
    assign()
    place()
