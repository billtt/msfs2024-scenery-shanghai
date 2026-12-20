"""Verify the SDK build and produce two separately installable Community archives."""

import hashlib
import zipfile
from pathlib import Path

from tools.approach import DEST, MAIN, PATCH, VERSION
from tools.verify_approach import verify


def main():
    packages = DEST / "Packages"
    verify(packages)
    out = Path("dist") / f"v{VERSION}"
    out.mkdir(parents=True, exist_ok=True)
    hashes = []
    for key, package in (("Approach", MAIN), ("SamScene-Patch", PATCH)):
        path = out / f"Shanghai-S20-{key}-v{VERSION}.zip"
        files = {
            f.relative_to(packages).as_posix(): f
            for f in sorted((packages / package).rglob("*"))
            if f.is_file()
        }
        files.update({"README.txt": Path("windows/Approach.txt"), "SOURCES.md": Path("windows/SOURCES.md")})
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for name, source in files.items():
                archive.write(source, name)
        with zipfile.ZipFile(path) as archive:
            assert archive.namelist() == list(files)
            for name, source in files.items():
                assert archive.read(name) == source.read_bytes(), name
        hashes.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n")
        print(path, path.stat().st_size, "bytes")
    (out / "SHA256SUMS.txt").write_text("".join(hashes), encoding="ascii", newline="\n")


if __name__ == "__main__":
    main()
