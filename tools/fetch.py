"""Download only the source tiles used by this project. No API keys."""

import argparse
import concurrent.futures
import hashlib
from pathlib import Path

import rasterio
import requests
from rasterio.warp import transform_bounds
from rasterio.windows import from_bounds

CACHE = Path("cache")
OSM = "https://download.openstreetmap.fr/extracts/asia/china/"
FILES = {
    "2433.zip": ("https://ndownloader.figshare.com/files/54116810", "36af44768b4da6efb35e88911b4ca263"),
    "2435.zip": ("https://ndownloader.figshare.com/files/54116807", "baaf0b935d6cc0b77a0d02bcb878a931"),
}
S2 = [
    ("2026/11/S2A_51RUQ_20261130_1_L2A", "TCI"),
    ("2026/11/S2A_51RUQ_20261130_1_L2A", "SCL"),
    ("2026/8/S2B_51RUQ_20260802_0_L2A", "TCI"),
    ("2026/8/S2B_51RUQ_20260802_0_L2A", "SCL"),
]


def fetch_file(filename, url, md5):
    path = CACHE / filename
    if not path.exists() or digest(path) != md5:
        temp = path.with_suffix(".part")
        with requests.get(url, stream=True, timeout=120) as r, temp.open("wb") as fp:
            r.raise_for_status()
            for chunk in r.iter_content(262144):
                fp.write(chunk)
        if digest(temp) != md5:
            raise RuntimeError("Checksum error for " + filename)
        temp.replace(path)
    print(filename, md5, flush=True)


def digest(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "md5").hexdigest()


def window(item, airports=False):
    scene, band = item
    url = (
        "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/51/R/UQ/"
        + scene
        + "/"
        + band
        + ".tif"
    )
    folder = CACHE / "air" if airports else CACHE
    folder.mkdir(exist_ok=True)
    out = folder / (scene.split("/")[-1] + "_" + band + ".tif")
    if out.exists():
        return
    print("Reading", url, flush=True)
    with rasterio.Env(
        GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
        GDAL_HTTP_MAX_RETRY=3,
        GDAL_HTTP_RETRY_DELAY=2,
        GDAL_HTTP_TIMEOUT=45,
    ):
        with rasterio.open(url) as src:
            box = (121.24, 30.99, 121.915, 31.325) if airports else (121.33, 31.11, 121.66, 31.39)
            bounds = transform_bounds("EPSG:4326", src.crs, *box)
            w = from_bounds(*bounds, src.transform).round_offsets().round_lengths()
            if (
                w.col_off < 0
                or w.row_off < 0
                or w.col_off + w.width > src.width
                or w.row_off + w.height > src.height
            ):
                raise ValueError(f"Scene does not cover requested area: {w}")
            arr = src.read(window=w)
            meta = src.meta.copy()
            meta.update(
                width=w.width,
                height=w.height,
                transform=src.window_transform(w),
                compress="deflate",
                tiled=True,
            )
            with rasterio.open(out.with_suffix(".part"), "w", **meta) as dst:
                dst.write(arr)
            out.with_suffix(".part").replace(out)
            print(out, arr.shape, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--satellite-only", action="store_true")
    parser.add_argument("--airports-only", action="store_true")
    args = parser.parse_args()
    CACHE.mkdir(exist_ok=True)
    if not (args.satellite_only or args.airports_only):
        for name, (url, md5) in FILES.items():
            fetch_file(name, url, md5)
        name = "shanghai.osm.pbf"
        chksum = requests.get(OSM + name + ".md5", timeout=40)
        chksum.raise_for_status()
        fetch_file(name, OSM + name, chksum.text.split()[0])
        state = requests.get(OSM + "shanghai.state.txt", timeout=40)
        state.raise_for_status()
        (CACHE / "shanghai.state.txt").write_bytes(state.content)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        if not args.airports_only:
            list(pool.map(window, S2))
        list(pool.map(window, S2, [True] * len(S2)))
