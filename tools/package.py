"""Assemble portable, individually checksummed Windows SDK source archives."""

import argparse
import zipfile
from pathlib import Path

from shanghai.delivery import digest, prepare

DIST = Path("dist")


def package(mode, root=Path("build")):
    folder = root / mode
    paths = prepare(folder, mode)
    DIST.mkdir(exist_ok=True)
    archive = DIST / ("Shanghai-S20-" + mode.title() + "-SDK.zip")
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in paths:
            z.write(p, Path("SH24-" + mode.title()) / p.relative_to(folder))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert len(z.namelist()) == len(set(z.namelist())) == len(paths)
    print(archive, len(paths), "files", archive.stat().st_size, digest(archive), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("build"))
    ap.add_argument("--mode", choices=["full", "lite", "both"], default="both")
    args = ap.parse_args()
    for mode in ["full", "lite"] if args.mode == "both" else [args.mode]:
        package(mode, args.root)
