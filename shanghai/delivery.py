"""Windows source checksums cover the SDK inputs, excluding any later compiler outputs."""

import csv
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

from .geo import ll


def digest(f):
    with f.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def locations(folder, focus):
    """WGS84 field guide with emission factors from the actual SDK library."""
    names = ["", *focus["groups"]]
    with gzip.open("data/models.json.gz", "rt", encoding="utf-8") as stream:
        models = json.load(stream)
    with np.load("data/sites.npz") as data:
        rows = {k: data[k] for k in ("group", "model", "center", "source")}
    group = rows["group"]
    sites = rows["model"]
    default = ~np.isin(group, [names.index(key) for key in focus["samscene"]])
    weights = [0.2126, 0.7152, 0.0722]
    project = folder / "PackageSources" / "sh24_s20_models"
    columns = [
        "group",
        "group_zh",
        "site_zh",
        "default",
        "lat_wgs84",
        "lon_wgs84",
        "model_height_m",
        "height_source",
        "light_profile",
        "emissive_R",
        "emissive_G",
        "emissive_B",
        "multiplier_Y",
        "model",
    ]
    labels = [
        "邻近推断",
        "遥感估高",
        "楼层推算",
        "地图标注高度",
        "同组推算",
        "公开资料高度",
        "机场周边估高",
        "资料与外观估算",
    ]
    with (folder / "Locations.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        out = csv.writer(stream)
        out.writerow(columns)
        for g, key in enumerate(names[1:], 1):
            filter_ = np.flatnonzero(group == g)
            for i in filter_:
                m = models[sites[i]]
                source = project / m["key"] / (m["key"] + "_LOD00.gltf")
                rgb = json.loads(source.read_bytes())["materials"][0]["emissiveFactor"]
                lon, lat = ll(rows["center"][i])
                out.writerow(
                    [
                        key,
                        focus["groups"][key],
                        m["label"],
                        "开" if default[i] else "关",
                        f"{lat:.7f}",
                        f"{lon:.7f}",
                        m["dims"][2],
                        labels[rows["source"][i]],
                        m["light"],
                        *rgb,
                        round(float(np.dot(rgb, weights)), 4),
                        m["key"],
                    ]
                )


def prepare(folder, mode):
    stats = json.loads(Path("data/stats.json").read_bytes())
    for name in ["Build.cmd", "Build-All.cmd", "Build.ps1", "README.txt", "SOURCES.md"]:
        file = Path("windows") / name
        raw = file.read_text(encoding="utf-8").replace("\n", "\r\n")
        (folder / name).write_text(
            raw, encoding="utf-8-sig" if file.suffix == ".txt" else "utf-8", newline=""
        )
    paths = [folder / "ShanghaiS20.xml"]
    for directory in ["PackageDefinitions", "PackageSources", "Optional"]:
        paths += sorted(
            p for p in (folder / directory).rglob("*") if p.is_file() and not p.name.startswith(".")
        )
    index = dict(
        variant=mode, buildings=stats["placements" if mode == "full" else "lite_placements"], files=[]
    )
    focus = json.loads(Path("data/focus.json").read_bytes())
    locations(folder, focus)
    index.update(
        groups=stats["focus_groups"],
        defaultOff=focus["samscene"],
        masks=stats[mode + "_mask_count"],
        groupMasks=stats["group_masks"],
        lastCity=stats["placements"] - stats["focus_models"],
        selectionId=stats["selection_id"],
    )
    for f in paths:
        index["files"].append(
            dict(path=f.relative_to(folder).as_posix(), bytes=f.stat().st_size, sha256=digest(f))
        )
    (folder / "SourceIndex.json").write_text(json.dumps(index, separators=(",", ":")) + "\n")
    extra = [
        "Build.cmd",
        "Build-All.cmd",
        "Build.ps1",
        "README.txt",
        "SOURCES.md",
        "Locations.csv",
        "SourceIndex.json",
    ]
    return [folder / x for x in extra] + paths
