"""Baked, repeatable variations. No per-window point lights or frame callbacks."""

import numpy as np

# Each entry is a linear RGB tint at a given relative output. Lighting is
# white-balanced for the night environment, not an absolute lux measurement.
PROFILES = (
    (1.00, 1.00, 1.00),  # neutral for signs and white skyline trim
    (0.19, 0.105, 0.055),
    (0.24, 0.175, 0.113),
    (0.23, 0.250, 0.275),
    (0.41, 0.244, 0.139),
    (0.44, 0.366, 0.306),
    (0.32, 0.397, 0.485),
    (0.66, 0.455, 0.285),
    (0.66, 0.593, 0.510),
    (0.53, 0.628, 0.726),
    (0.91, 0.694, 0.44),
    (1.06, 0.97, 0.88),
    (0.84, 0.955, 1.07),
    (0.09, 0.066, 0.035),
    (0.075, 0.094, 0.12),
)
WARM = (1, 2, 3, 4, 4, 5, 5, 6, 7, 8, 9, 10, 11, 12, 13)
COOL = (2, 3, 5, 6, 6, 8, 9, 9, 10, 11, 12, 12, 14)
YARD = (1, 2, 3, 4, 5, 6, 13, 13, 14, 14)
SEED = 226029


def tint(index, emission=0.86):
    return [round(min(1, v * emission), 5) for v in PROFILES[index]]


def series(family):
    if family == "village":
        return (1, 1, 2, 2, 3, 4, 5, 6, 7, 13, 13, 14)
    if family in ("metal", "manuf", "garden"):
        return YARD
    if family in ("office", "campus", "podium"):
        return COOL
    return WARM


def variants(models, rows):
    """Vary neighbourhood repetition while keeping instancing useful.

    Only heavily reused prototypes get alternate lighting. The geometry seed
    stays the same. Additional UV seeds change which flats are occupied.
    """
    refs = rows["model"]
    counts = np.bincount(refs, minlength=len(models))
    out = []
    for base, m in enumerate(models):
        profile = series(m["family"])
        rng = np.random.default_rng(SEED + m["seed"])
        if "rings" in m:
            i = (
                0
                if m.get("focus") in ("ascott", "aia", "raffles", "site91", "theatre")
                else int(rng.choice(profile))
            )
            if m.get("focus") == "ming":
                i = {
                    1224346042: 5,
                    1224346044: 9,
                    1224346046: 4,
                    1224346048: 7,
                    1224346050: 2,
                    1224346052: 6,
                    1224346054: 10,
                }[m["source_id"]]
            out.append(dict(m, light=i, window=m["seed"]))
        else:
            out.append(dict(m, light=int(rng.choice(profile)), window=m["seed"]))
    # Site-based hash rather than iteration order: Full and Lite agree on
    # every shared position and so do all three LODs.
    cx, cy = np.rint(rows["center"].T * 100).astype(np.int64)
    salt = (cx * 73856093) ^ (cy * 19349663) ^ SEED
    salt = (salt ^ (salt >> 16)) & 0x7FFFFFFF
    salt = (salt * 2654435761) % 2147483647
    base_refs = refs.copy()
    for base, m in enumerate(models):
        if counts[base] < 70 or "rings" in m:
            continue
        family = m["family"]
        rng = np.random.default_rng(1483 + m["seed"])
        primaries = series(family)
        low = [n for n in primaries if max(PROFILES[n]) < 0.36]
        high = [n for n in primaries if max(PROFILES[n]) >= 0.63] or [5, 6, 7]
        medium = [n for n in primaries if 0.36 <= max(PROFILES[n]) < 0.63]
        schemes = [int(rng.choice(low)), int(rng.choice(high))]
        if counts[base] >= 420:
            schemes.insert(1, int(rng.choice(medium)))
        ix = np.flatnonzero(base_refs == base)
        order = salt[ix] % len(schemes)
        for j, mood in enumerate(schemes):
            if j == 0:
                out[base]["light"] = mood
                continue
            refs[ix[order == j]] = len(out)
            out.append(dict(m, key=m["key"] + f"_l{j}", light=mood, window=m["seed"] + 7919 * j, base=base))
    return out
