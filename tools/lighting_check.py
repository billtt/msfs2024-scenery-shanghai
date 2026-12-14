"""Measure the actual lighting factors shipped by each SDK project.

This reads the material of each LOD directly. It measures relative linear
multipliers, not rendered brightness, physical colour temperature or lux.
"""

import json
from collections import Counter
from pathlib import Path

import numpy as np
import shapely as s

from shanghai.sdk import DATA, DAY_NIGHT, LIB, read

W = [0.2126, 0.7152, 0.0722]


def values(root, models, used):
    multipliers = np.full((len(models), 3), np.nan)
    for j in np.unique(used):
        key = models[j]["key"]
        rows = []
        for lod in range(3):
            path = root / "PackageSources" / LIB / key / f"{key}_LOD{lod:02}.gltf"
            mat = json.loads(path.read_bytes())["materials"][0]
            assert mat["extensions"][DAY_NIGHT]["enabled"] is True
            rows.append(mat["emissiveFactor"])
        if not rows[0] == rows[1] == rows[2]:
            raise ValueError(f"{key} changes its emission factor with LOD")
        multipliers[j] = rows[0]
    return multipliers


def lighting_stats(target, rgb, pos, base, profile):
    # Nearest other pivot within the selected density. In a distance tie
    # return one row. Nearby towers can legitimately have the same colour.
    pts = s.points(pos[target])
    a, b = s.STRtree(pts).query_nearest(pts, exclusive=True, all_matches=False)
    assert len(a) == len(pts)
    same = base[target][a] == base[target][b]
    change = profile[target][a] != profile[target][b]
    r, g, b = rgb[target].T
    categories = np.where(r > b * 1.25, "warm", np.where(b > r * 1.13, "cool", "neutral"))
    return dict(
        sites=len(a),
        profiles=len(np.unique(profile[target])),
        tones=dict(Counter(categories.tolist())),
        coefficient_p10_p50_p90=np.percentile(rgb[target] @ W, [10, 50, 90]).round(4).tolist(),
        city_mean=round(float(np.mean(rgb[target] @ W)), 6),
        nearest_site_other_profile_pct=round(float(change.mean() * 100), 2),
        nearest_site_same_shape=int(same.sum()),
        other_profile_for_same_shape_nearest_pct=round(float(change[same].mean() * 100), 2),
    )


def main():
    root = Path("reports")
    root.mkdir(exist_ok=True)
    models = read("models.json.gz")
    focus = json.loads((DATA / "focus.json").read_bytes())
    names = ["", *focus["groups"]]
    with np.load(DATA / "sites.npz") as dat:
        rows = dict(dat)
    sites = rows["model"]
    lite = rows["lite"]
    group = rows["group"]
    default = ~np.isin(group, [names.index(key) for key in focus["samscene"]])
    common = values(Path("build/full"), models, sites)[sites]
    alternate = values(Path("build/lite"), models, sites[lite])[sites[lite]]
    np.testing.assert_array_equal(common[lite], alternate)
    base = np.array([o.get("base", i) for i, o in enumerate(models)])[sites]
    profile = np.array([o["light"] for o in models])[sites]
    report = dict(
        scope="SDK default placements. Linear glTF emission multipliers before texture and exposure. Warm R/B > 1.25, cool B/R > 1.13. The nearest neighbour statistics are per location, with one neighbour per site.",
        matching_LODs=True,
        matching_full_lite_sites=len(alternate),
        full=lighting_stats(default, common, rows["center"], base, profile),
        lite=lighting_stats(lite & default, common, rows["center"], base, profile),
        by_group={},
    )
    for g, key in enumerate(names[1:], 1):
        report["by_group"][key] = np.round(common[group == g] @ W, 4).tolist()
    full = (Path("build/full") / "Locations.csv").read_bytes()
    assert full == (Path("build/lite") / "Locations.csv").read_bytes()
    (root / "locations.csv").write_bytes(full)
    (root / "lighting.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(report["full"])


if __name__ == "__main__":
    main()
