"""Calculate weighted resource and rooftop totals from the actual exported triangles."""

import json
from pathlib import Path

import numpy as np
import shapely as s

from shanghai.sdk import DATA, LIB, read


def surface(folder, key, lod):
    path = folder / key / (key + f"_LOD{lod:02}.gltf")
    d = json.loads(path.read_bytes())
    raw = path.with_suffix(".bin").read_bytes()
    nv = d["accessors"][0]["count"]
    v = np.frombuffer(raw, "<f4", nv * 8).reshape(-1, 8)
    t = np.frombuffer(raw, "<u2", d["accessors"][3]["count"], d["bufferViews"][1]["byteOffset"]).reshape(
        -1, 3
    )
    roofs = t[v[t[:, 0], 4] > 0.0001]
    # Union the top-facing triangles. Never double-count a roof covered by its penthouse.
    area = 0
    if lod == 0:
        faces = v[roofs][:, :, [0, 2]]
        area = s.union_all(s.polygons(faces), grid_size=0.001).area
    return area, nv, len(t)


def main():
    folder = Path("build/full/PackageSources") / LIB
    models = read("models.json.gz")
    with np.load(DATA / "sites.npz") as data:
        idx, scale, lite, center = [data[k] for k in ("model", "scale", "lite", "center")]
    stats = np.array([[surface(folder, m["key"], i) for i in range(3)] for m in models])
    assert (stats[:, 0, 0] > 0).all()
    area = stats[idx, 0, 0] * scale**2
    values = {}
    for k, mask in [("full", np.ones(len(idx), bool)), ("lite", lite)]:
        used = np.unique(idx[mask])
        grid = np.floor((center[mask] + 32000) / 1000).astype(int)
        assert ((grid >= 0) & (grid < 80)).all()
        tiled = np.bincount(grid[:, 0] + grid[:, 1] * 80, minlength=6400)
        instances = stats[idx[mask]]
        source = Path("build") / k
        files = [
            p
            for p in source.rglob("*")
            if p.is_file()
            and not p.name.startswith(".")
            and "Variants" not in p.parts
            and "Packages" not in p.parts
        ]
        values[k] = dict(
            placements=int(mask.sum()),
            unique_models=len(used),
            models_with_one_placement=int((np.bincount(idx[mask]) == 1).sum()),
            model_lod_files=int(len(used) * 3),
            project_files=len(files),
            source_bytes=sum(p.stat().st_size for p in files),
            shared_png_count=sum(p.suffix == ".png" for p in files),
            shared_png_bytes=sum(p.stat().st_size for p in files if p.suffix == ".png"),
            sum_individual_roof_projections_km2=round(area[mask].sum() / 1e6, 3),
            occupied_1km_cells=int(np.sum(tiled > 0)),
            peak_positions_per_1km_cell=int(tiled.max()),
            total_triangles_if_all_same_lod=instances[:, :, 2].sum(axis=0).astype(int).tolist(),
            mean_triangles_per_instance=instances[:, :, 2].mean(0).round(2).tolist(),
        )
    values["lite_vs_full"] = dict(
        fewer_instances_pct=round(100 * float(1 - lite.mean()), 2),
        retained_projected_roof_area_pct=round(100 * area[lite].sum() / area.sum(), 2),
        fewer_triangles_if_all_same_lod_pct=(
            100 - 100 * stats[idx[lite], :, 2].sum(0) / stats[idx, :, 2].sum(0)
        )
        .round(2)
        .tolist(),
    )
    values["note"] = (
        "Nadir LOD0 roof projections include overhangs. Per-site totals, before subtracting overlaps between buildings. Triangle counts assume every instance at the same detail level. These are not frame times or simulator memory measurements."
    )
    Path("reports").mkdir(exist_ok=True)
    Path("reports/metrics.json").write_text(json.dumps(values, indent=2) + "\n")
    print(json.dumps(values["lite_vs_full"]))


if __name__ == "__main__":
    main()
