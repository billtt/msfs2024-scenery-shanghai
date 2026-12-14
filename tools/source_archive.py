"""Bundle the source code and compact offline inputs independently of SDK projects."""

import zipfile
from pathlib import Path

from shanghai.delivery import digest

DIST = Path("dist")
NAME = "Shanghai-S20-Source"


def directory():
    for name in [
        ".gitattributes",
        ".gitignore",
        "README.md",
        "pyproject.toml",
        "requirements.txt",
        "requirements-geo.txt",
    ]:
        yield Path(name)
    for name in ["ming-uniform", "ming-night", "sign-night", "pvg-village-day"]:
        path = Path("previews") / (name + ".png")
        if path.is_file():
            yield path
    for name in ["shanghai", "tools", "windows", "data", "art", "tests", "viewer", "reports"]:
        for path in sorted(Path(name).iterdir()):
            if path.is_file() and not path.name.startswith(".") and path.suffix != ".pyc":
                yield path


def main():
    DIST.mkdir(exist_ok=True)
    archive = DIST / (NAME + ".zip")
    paths = list(directory())
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=8) as z:
        for p in paths:
            z.write(p, Path(NAME) / p)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert len(z.namelist()) == len(paths) == len(set(z.namelist()))
    print(archive, len(paths), "files", archive.stat().st_size)
    products = [f"Shanghai-S20-{k}-SDK.zip" for k in ("Full", "Lite")] + [
        "Shanghai-S20-Preview.html",
        "Shanghai-S20-Gallery.zip",
        archive.name,
    ]
    hashes = [f"{digest(DIST / p)}  {p}\n" for p in products if (DIST / p).exists()]
    (DIST / "SHA256SUMS.txt").write_text("".join(hashes), encoding="ascii", newline="\n")


if __name__ == "__main__":
    main()
