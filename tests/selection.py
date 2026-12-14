"""Verify the exact viewer download in each freshly extracted Windows project."""

import json
import tempfile
import zipfile
from pathlib import Path

from shanghai.sdk import LIB, location_id
from tests.test_windows import run_ps


def main():
    cfg = Path("cache/Selection-viewer.txt").resolve()
    txt = cfg.read_text().splitlines()
    print("Viewer -> Build.ps1 import", *txt, sep="\n")
    slot = next(int(t.split()[-1]) for t in txt if t.startswith("hide "))
    assert txt[1:3] == ["off ming", "off ftz"] and txt[-1] == "gain 75"
    for name in ("Full", "Lite"):
        print("Validating", name, flush=True)
        with tempfile.TemporaryDirectory(dir="cache") as tmp:
            with zipfile.ZipFile(f"dist/Shanghai-S20-{name}-SDK.zip") as archive:
                archive.extractall(tmp)
            root = Path(tmp).resolve() / ("SH24-" + name)
            chosen = run_ps(root / "Build.ps1", "-Selection", str(cfg), "-PrepareOnly")
            print(chosen.stdout.split("SDK project:")[0].replace(str(cfg), cfg.name))
            assert chosen.returncode == 0, chosen.stdout + chosen.stderr
            project = next((root / "Variants").iterdir())
            idx = json.loads((root / "SourceIndex.json").read_bytes())
            assert (
                "Buildings: %d | Polygons: %d | Hidden: 1" % (idx["buildings"] - 11, idx["masks"] - 6)
                in chosen.stdout
            )
            scene = project / "PackageSources/scene"
            for folder in [scene, root / "PackageSources/scene"]:
                hits = sum(
                    file.read_bytes().count(location_id(slot).encode())
                    for file in folder.glob("sh24_buildings_*.xml")
                )
                assert hits == int(folder != scene)
            assert not list(scene.glob("*_ftz.xml")) and not list(scene.glob("*_ming.xml"))
            assert len(list(scene.glob("*_raffles.xml"))) == 2
            lights = list((project / "PackageSources" / LIB).glob("sh24_ascott_ascott*/*.gltf"))
            assert len(lights) == 3
            for m in lights:
                a = json.loads(m.read_bytes())["materials"][0]
                assert a["emissiveFactor"] == [0.645] * 3
        print("PASS, custom group pairs, hidden site and brightness preserved. No SDK run.", flush=True)


if __name__ == "__main__":
    main()
