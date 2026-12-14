"""Rebuild both SDK projects in an empty directory from a source-only ZIP.

The optional --raw pass starts with the *cached, dated* OSM/3D-GloBFP/Sentinel
inputs and also compares the reconstructed offline snapshot. No network access.
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from shanghai.delivery import digest
from tools.source_archive import DIST, NAME


def tree(path):
    return {
        f.relative_to(path).as_posix(): digest(f)
        for f in path.rglob("*")
        if f.is_file() and not f.name.startswith(".")
    }


def compare(title, baseline, candidate):
    diff = sorted(p for p in baseline.keys() | candidate.keys() if baseline.get(p) != candidate.get(p))
    if diff:
        raise AssertionError(f"{title}: {len(diff)} files differ, including {diff[:6]}")
    print(f"{title}: {len(baseline)} files, byte-identical", flush=True)


def main(raw):
    def execute(module, *args):
        subprocess.run([sys.executable, "-B", "-m", module, *args], cwd=root, check=True)

    Path("cache").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=Path("cache").resolve()) as tmp:
        root = Path(tmp) / NAME
        with zipfile.ZipFile(DIST / (NAME + ".zip")) as fp:
            assert fp.testzip() is None
            fp.extractall(tmp)
        assert not (root / "build").exists()
        if raw:
            cache = Path("cache")
            out = root / "cache"
            out.mkdir()
            from tools.fetch import FILES, S2
            from tools.fetch import digest as md5

            expected = json.loads((root / "data/stats.json").read_bytes())
            for name, (_, checksum) in {**FILES, "shanghai.osm.pbf": ("", expected["osm_md5"])}.items():
                if md5(cache / name) != checksum:
                    raise ValueError(f"Dated input missing or changed: {name}")
            names = [*FILES, "shanghai.osm.pbf", "shanghai.state.txt"] + [
                f"{scene.split('/')[-1]}_{band}.tif" for scene, band in S2
            ]
            (out / "air").mkdir()
            names += [f"air/{scene.split('/')[-1]}_{band}.tif" for scene, band in S2]
            manifest = (root / "reports/inputs.sha256").read_text(encoding="ascii").splitlines()
            hashes = {name: sha for sha, name in (row.split("  ", 1) for row in manifest)}
            if set(hashes) != set(names) or len(hashes) != len(manifest):
                raise ValueError("The source list does not match the raw snapshot.")
            for name in names:
                if digest(cache / name) != hashes[name]:
                    raise ValueError(f"Raw input checksum mismatch: {name}")
                shutil.copyfile(cache / name, out / name)
            print(f"Validated {len(hashes)} dated files by SHA-256", flush=True)
            for mod in ("extract", "sources", "plan", "enrich", "snapshot"):
                execute("shanghai." + mod)
        compare("Offline snapshot", tree(Path("data")), tree(root / "data"))
        execute("shanghai.sdk")
        for mode in ["full", "lite"]:
            subject = root / "build" / mode
            hashes = tree(subject)
            compare(mode + " project", tree(Path("build") / mode), hashes)
            prefix = "SH24-" + mode.title()
            with zipfile.ZipFile(DIST / ("Shanghai-S20-" + mode.title() + "-SDK.zip")) as fp:
                assert fp.testzip() is None
                fp.extractall(root)
            compare(mode + " Windows ZIP", hashes, tree(root / prefix))
            print("SourceIndex sha256", hashes["SourceIndex.json"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", action="store_true")
    main(parser.parse_args().raw)
