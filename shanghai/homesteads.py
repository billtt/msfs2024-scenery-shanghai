"""Small courtyard houses on the eastern coastal plain near the Pudong approaches.

Use local land-cover and a cluster of similarly small roofs as evidence, not
the distance to the airfield alone. This is a visual prior, not a survey.
"""

import numpy as np
import shapely as s
from scipy.cluster.vq import kmeans2
from scipy.spatial import cKDTree

from .extract import load
from .plan import envelopes, indices


def adapt(models, rows, stats, polygons):
    zone = load("airports")[0]["ZSPD"]["zone"]
    c = rows["center"]
    target = rows["target"]
    sources = rows["source"]
    refs = rows["model"]
    shared = np.array(["rings" not in o for o in models])[refs]
    within = s.contains_xy(zone, *c.T)
    keys = rows["ids"]
    # Only the unmapped remote supplement is eligible. Drop the manual,
    # measured, individual and OSM parcels, including mapped hotels.
    sites = np.flatnonzero(within & shared & (keys < 0) & np.isin(sources, [0, 1, 6]))
    if len(sites) < 20:
        return
    _, ids, _, _, _, _, _, _, red, blue, _, _, _, landuse, _, _ = load("candidates")
    index = {value: j for j, value in enumerate(ids) if value < 0}
    ref = np.array([index[keys[i]] for i in sites])
    red_site = np.zeros(len(c), bool)
    red_site[sites] = red[ref]
    footprints = s.area(polygons)
    dims = np.array([m["dims"] for m in models])[refs] * rows["scale"][:, None]
    distances, idx = cKDTree(c[within]).query(c[sites], k=17)
    peers = np.flatnonzero(within)[idx]
    low = (np.median(target[peers], axis=1) <= 13) & (np.median(footprints[peers], axis=1) < 365)
    small = (target[peers] < 13.7) & (footprints[peers] < 420)
    chosen = low & (distances[:, 9] < 152) & (small.sum(1) >= 8)
    chosen &= (footprints[sites] < 570) & (dims[sites, 0] < 39) & (dims[sites, 1] < 21)
    chosen &= ~np.isin(landuse[ref], ["commercial", "industrial", "campus", "retail", "construction"])
    chosen &= ~blue[ref] & (red_site[peers].sum(1) >= 4)
    use = sites[chosen]
    if not len(use):
        return
    size = dims[use].copy()
    prior = target[use]
    # The local roof signal and footprint cannot distinguish one floor from
    # two. Keep lower readings. Limit outliers to three floors plus the ridge.
    floors = np.where(prior < 5.65, 1, np.where(prior >= 10.28, 3, 2))
    z = np.minimum(np.choose(floors - 1, [4.75, 7.82, 10.95]), np.maximum(4.35, prior * 1.16))
    size[:, 2] = z
    stats["homesteads"] = {
        "locations": len(use),
        "previously_over_14m": int((prior > 14).sum()),
        "previously_over_25m": int((prior > 25).sum()),
        "red_roof_evidence": int(red_site[use].sum()),
    }
    # A small codebook per tile colour, with a uniform fit inside the
    # already validated lot. Colour evidence is strongest for red roofs.
    start = len(models)
    for material, budget in [(12, 25), (13, 15)]:
        pick = np.flatnonzero(red_site[use] == (material == 12))
        if not len(pick):
            continue
        dims_ = size[pick]
        X = indices(dims_)
        rng = np.random.default_rng(4666 + material)
        count = min(len(X), budget)
        centers, _ = kmeans2(X, count, iter=18, minit="++", rng=rng)
        closest = cKDTree(X).query(centers)[1]
        raw = dims_[closest]
        ratio = dims_[:, None, :] / raw[None, :, :]
        # Keep every new footprint inside the existing building to avoid
        # moving or widening any house into a road or a neighbour.
        scales = np.minimum(ratio[:, :, :2].min(axis=2) * 0.997, ratio[:, :, 2] * 1.07)
        scales = np.minimum(scales, 1.21)
        diff = np.log(ratio / scales[:, :, None])
        costs = (diff**2 * [0.95, 1.13, 2.1]).sum(2) + 0.15 * np.log(scales) ** 2
        costs += np.abs(floors[pick, None] - floors[pick[closest]][None, :]) * 0.18
        best = costs.argmin(1)
        for j in np.unique(best):
            pos = pick[best == j]
            sites_j = use[pos]
            refs[sites_j] = len(models)
            rows["scale"][sites_j] = scales[best == j, j]
            seed = 52133 + len(models) - start
            models.append(
                dict(
                    key=f"sh24_village_{material}_{j:02}",
                    family="village",
                    seed=seed,
                    roof=material,
                    dims=raw[j].round(3).tolist(),
                    floors=int(floors[pick[closest[j]]]),
                )
            )
    end = len(models)
    # Repeated plots often have different extensions. The banks of a canal
    # should not have identical porch and chimney locations along their length.
    for j in range(start, end):
        hits = use[refs[use] == j]
        if len(hits) < 85:
            continue
        template = models[j]
        noise = (np.rint(c[hits, 0] * 17).astype(int) * 53477) ^ (
            np.rint(c[hits, 1] * 11).astype(int) * 36389
        )
        bins = 2 if len(hits) < 265 else 3
        groups = (noise ^ (noise >> 11)) % bins
        for k in range(1, bins):
            refs[hits[groups == k]] = len(models)
            models.append(dict(template, key=template["key"] + f"_v{k}", seed=template["seed"] + 1019 * k))
    stats["homesteads"]["size_classes"] = end - start
    stats["homesteads"]["templates"] = len(models) - start
    target[use] = z
    sources[use] = 6
    fit = np.array([o["dims"] for o in models])[refs[use]] * rows["scale"][use, None]
    assert np.all(fit[:, :2] <= size[:, :2]) and (fit[:, 2] < 13).all()
    polygons[use] = envelopes(c[use], fit[:, 0], fit[:, 1], rows["angle"][use].astype(float))
    stats["homesteads"]["fit_height_p10_p50_p90_m"] = (
        np.percentile(fit[:, 2], [10, 50, 90]).round(2).tolist()
    )
    stats["homesteads"]["mean_roof_fit_pct"] = round(
        float(np.prod(fit[:, :2] / size[:, :2], axis=1).mean() * 100), 2
    )
    print("Pudong farmhouses", stats["homesteads"], flush=True)
