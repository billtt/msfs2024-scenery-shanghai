"""Estimate untagged members of matching apartment rows without flattening a district."""

import numpy as np
from scipy.spatial import cKDTree


def analogous(c, w, d, angle, district, alt, candidates, queries, k=7):
    """Select physically close, parallel buildings of similar length, depth and scale."""
    # Twice the angle handles the discontinuity at +-90°. Height is checked
    # independently, so even physically close low/high wings are not merged.
    features = np.column_stack(
        [c, 405 * np.log(w), 445 * np.log(d), 163 * np.cos(2 * angle), 163 * np.sin(2 * angle)]
    )
    rows = np.flatnonzero(candidates)
    ix = np.flatnonzero(queries)
    if not len(rows) or not len(ix):
        return ix, np.zeros((len(ix), 0), int), np.zeros((len(ix), 0), bool)
    distance, index = cKDTree(features[rows]).query(features[ix], k=list(range(1, min(len(rows), k) + 1)))
    other = rows[index]
    ref = ix[:, None]
    same = (district[ref] > 0) & (district[ref] == district[other])
    keep = (distance < np.where(same, 164, 82)) & (other != ref)
    keep &= np.abs(np.log(w[other] / w[ref])) < np.where(same, 0.25, 0.14)
    keep &= np.abs(np.log(d[other] / d[ref])) < np.where(same, 0.195, 0.13)
    keep &= np.abs(np.sin(angle[other] - angle[ref])) < np.where(same, 0.13, 0.07)
    ratio = alt[ref] / np.maximum(alt[other], 3)
    keep &= ((ratio > 0.57) & (ratio < 1.67)) | (alt[ref] < 3) | (alt[other] < 3)
    return ix, other, keep


def adjusted_heights(c, w, d, angle, district, alt, eligible, observed, prior):
    """A remote-only estimate for analogous rows, followed by direct neighbour evidence."""
    geometry = (c, w, d, angle, district, alt)
    estimates = prior.copy()
    peers = eligible & (alt > 3) & (alt < 150)
    ix, other, ok = analogous(*geometry, peers, peers & (observed == 0), 8)
    use = ok.sum(axis=1) >= 2
    matching = ix[use]
    candidates = np.where(ok[use], prior[other[use]], np.nan)
    if len(matching):
        median = np.nanmedian(candidates, 1)
        spread = np.nanmedian(np.abs(candidates - median[:, None]), 1)
        trust = (spread < np.maximum(3.5, median * 0.14)) & (
            np.abs(prior[matching] - median) < np.maximum(7, median * 0.32)
        )
        corrected = matching[trust]
        estimates[corrected] = 0.45 * prior[corrected] + 0.55 * median[trust]
    else:
        corrected = np.empty(0, int)

    ix, other, ok = analogous(*geometry, eligible & (observed > 0), eligible & (observed == 0), 4)
    use = ok.any(axis=1)
    matches = ix[use]
    if len(matches):
        heights = np.where(ok[use], observed[other[use]], np.nan)
        target = np.nanmedian(heights, 1)
        delta = np.abs(heights - target[:, None])
        clear = (ok[use].sum(1) > 1) & (np.nansum(delta, axis=1) < 5.5)
        # Only accept a large discrepancy if multiple measured neighbours agree.
        allowed = (
            clear | (alt[matches] < 3) | (np.abs(target - prior[matches]) < np.maximum(11, target * 0.42))
        )
        heights = np.where(clear | (alt[matches] < 3), target, 0.17 * prior[matches] + 0.83 * target)
        matches = matches[allowed]
        estimates[matches] = heights[allowed]
    return estimates, matches, corrected
