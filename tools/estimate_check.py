"""Five-fold comparison inside tagged housing blocks. Only assesses the height priors."""

import json
from pathlib import Path

import numpy as np

from shanghai.estates import adjusted_heights
from shanghai.plan import assign


def summary(y, p):
    error = np.abs(y - p)
    return dict(
        n=len(y),
        mean_abs_m=round(float(error.mean()), 2),
        p50_p90_p99_m=np.percentile(error, [50, 90, 99]).round(2).tolist(),
        under_4m_pct=round(100 * float((error < 4).mean()), 2),
    )


def main():
    c, w, d, theta, estate, alt, eligible, observed, prior, ids = assign(audit_only=True)
    tagged = eligible & (observed > 3) & (alt > 3) & (alt < 150)
    # Group every shell of an OSM area into the same split.
    fold = (ids * 163391 + 19771) % 104729 % 5
    predicted = prior.copy()
    by_tags = np.zeros(len(ids), bool)
    for held in range(5):
        train = np.where((fold != held) & tagged, observed, 0)
        estimate, matches, _ = adjusted_heights(c, w, d, theta, estate, alt, eligible, train, prior)
        test = (fold == held) & tagged
        predicted[test] = estimate[test]
        by_tags[matches[test[matches]]] = True
    groups = {
        "all_test_rows": tagged,
        "eligible_for_tag_transfer": by_tags,
        "remote_peers_only": tagged & ~by_tags,
    }
    report = {
        "note": "Comparison to tagged height or 3.05 m per tagged residential level before prototype fitting. Same estate neighbours can be in training. Not an independent field survey or city-wide error estimate."
    }
    for label, k in groups.items():
        report[label] = dict(
            before=summary(observed[k], prior[k]), after=summary(observed[k], predicted[k])
        )
    Path("reports").mkdir(exist_ok=True)
    Path("reports/heights.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
