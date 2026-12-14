import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np

from shanghai.sdk import location_id

PWSH = shutil.which("pwsh") or str(Path("cache/pwsh/pwsh").resolve())


def run_ps(script, *args, env=None):
    base = dict(
        os.environ,
        POWERSHELL_TELEMETRY_OPTOUT="1",
        MSFS2024_SDK="",
        MSFS2024_SDK_ROOT="",
        HOME=str(Path("cache/testhome").resolve()),
    )
    base.update(env or {})
    cmd = [PWSH, "-NoProfile", "-NonInteractive", "-File", str(script), *args]
    return subprocess.run(cmd, capture_output=True, text=True, env=base, timeout=120)


@unittest.skipUnless(Path(PWSH).exists(), "PowerShell unavailable")
class Shell(unittest.TestCase):
    def setUp(self):
        Path("cache").mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(prefix="SH24 上海 test ", dir=Path("cache").resolve())
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.entry = self.root / "Build.ps1"
        shutil.copyfile("windows/Build.ps1", self.entry)
        (self.root / "ShanghaiS20.xml").write_text("test")
        (self.root / "PackageSources/scene").mkdir(parents=True)
        index = {
            "variant": "smoke",
            "buildings": 2,
            "masks": 2,
            "groups": {"raffles": 1},
            "groupMasks": {"raffles": 1},
            "lastCity": 1,
            "selectionId": "test-selection",
            "defaultOff": ["raffles"],
            "files": [
                {"path": "ShanghaiS20.xml", "bytes": 4, "sha256": hashlib.sha256(b"test").hexdigest()}
            ],
        }
        (self.root / "SourceIndex.json").write_text(json.dumps(index))

    def test_missing_compiler(self):
        result = run_ps(self.entry, "-Tool", str(self.root / "missing"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not found", result.stdout)

    def test_wrong_checksum(self):
        (self.root / "ShanghaiS20.xml").write_text("oops")
        result = run_ps(self.entry, "-CheckOnly")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Checksum mismatch", result.stdout)

    def test_invalid_selection(self):
        test = self.root / "Selection.txt"
        for opts, match in [
            ("SH24 old", "does not match"),
            ("SH24 test-selection\noff nowhere", "Unknown group"),
            ("SH24 test-selection\nhide 2", "Not an ordinary building"),
            ("SH24 test-selection\nhide -1", "Invalid Selection"),
            ("SH24 test-selection\ngain 191", "Invalid light gain"),
            ("SH24 test-selection\ngain 30", "Invalid light gain"),
            ("SH24 test-selection\ngain 80\ngain 100", "Invalid light gain"),
            ("SH24 test-selection\nWrite-Host test", "Invalid Selection"),
        ]:
            with self.subTest(value=opts):
                test.write_text(opts, encoding="utf-8-sig")
                result = run_ps(self.entry, "-PrepareOnly")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(match, result.stdout)
                self.assertFalse((self.root / "Variants").exists())

    def test_extra_xml_rejected(self):
        (self.root / "PackageSources/scene/old.xml").write_text("<FSData/>")
        result = run_ps(self.entry, "-CheckOnly")
        self.assertIn("Unexpected extra XML", result.stdout)
        self.assertNotEqual(result.returncode, 0)

    @unittest.skipIf(os.name == "nt", "Use only the local POSIX test double on CI")
    def test_process(self):
        # A test double for process plumbing and file checks only. Test artifacts
        # live in the temporary directory, never in either SDK project.
        root = self.root / "SDK test"
        exe = root / "Tools/bin/fspackagetool.exe"
        exe.parent.mkdir(parents=True)
        exe.write_text("""#!/bin/sh
set -eu
test "$1" = "$PWD/ShanghaiS20.xml"
test "$2" = "-rebuild"
test "$3" = "-nopause"
test "$4" = "-forcesteam"
case "$TEST_CASE" in
 fail) exit 12 ;;
 text) echo "Build failed" ; exit 0 ;;
 missing) exit 0 ;;
esac
d='Packages/billtt-scenery-shanghai-s20'
mkdir -p "$d"
echo '{}' > "$d/manifest.json"
echo '{"content":[{"path":"models.bgl","size":4},{"path":"objects.bgl","size":4}]}' > "$d/layout.json"
printf test > "$d/models.bgl"
printf test > "$d/objects.bgl"
if [ "$TEST_CASE" = "stale" ]; then touch -t 202001011234 "$d"/*.bgl; fi
if [ "$TEST_CASE" = "trunc" ]; then printf xxx > "$d/models.bgl"; fi
echo "Test double completed, 0 errors."
""")
        exe.chmod(0o755)
        for case, msg in [
            ("fail", "code 12"),
            ("missing", "missing"),
            ("text", "reported build errors"),
            ("trunc", "Incomplete layout"),
            ("stale", "fresh BGL"),
            ("pass", "Built package"),
        ]:
            with self.subTest(case=case):
                result = run_ps(self.entry, "-ForceSteam", env=dict(TEST_CASE=case, MSFS2024_SDK=str(root)))
                self.assertEqual(
                    result.returncode, 0 if case == "pass" else 1, result.stdout + result.stderr
                )
                self.assertIn(msg, result.stdout, result.stdout + result.stderr)

    def test_archives(self):
        if not all(Path(f"dist/Shanghai-S20-{mode}-SDK.zip").exists() for mode in ("Full", "Lite")):
            self.skipTest("Generate both SDK archives first with python -m tools.package")
        for mode in ["Full", "Lite"]:
            with self.subTest(mode=mode):
                with zipfile.ZipFile(f"dist/Shanghai-S20-{mode}-SDK.zip") as z:
                    z.extractall(self.root)
                entry = self.root / ("SH24-" + mode) / "Build.ps1"
                result = run_ps(entry, "-CheckOnly")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("Source checksums passed", result.stdout)
                print(result.stdout.strip())
                self.check_groups(entry)

    def check_groups(self, entry):
        root = entry.parent
        index = json.loads((root / "SourceIndex.json").read_bytes())
        original = root / "PackageSources" / "scene"
        self.assertFalse((original / "sh24_buildings_raffles.xml").exists())
        self.assertFalse((original / "sh24_exclude_raffles.xml").exists())
        expected = index["buildings"]
        masks = index["masks"]
        default = run_ps(entry, "-PrepareOnly")
        self.assertEqual(default.returncode, 0, default.stdout + default.stderr)
        self.assertIn(f"Buildings: {expected - 1} | Polygons: {masks - 1}", default.stdout)
        self.assertFalse((root / "Variants").exists())
        with np.load("data/sites.npz") as sites:
            urban = sites["group"] == 0
            included = int(np.flatnonzero(urban & sites["lite"])[0]) + 1
            omitted = int(np.flatnonzero(urban & ~sites["lite"])[0]) + 1
        gain = 75 if index["variant"] == "full" else 175
        txt = f"SH24 {index['selectionId']}\noff ming\noff ftz\nhide {included}\nhide {omitted}\nhide {included}\ngain {gain}\n"
        (root / "Selection.txt").write_text(txt, encoding="utf-8")
        hide = 1 if index["variant"] == "lite" else 2
        if index["variant"] == "lite":
            custom = run_ps(entry, "-PrepareOnly", "-Selection", str(root / "Selection.txt"))
            self.assertIn("Already absent in Lite: 1", custom.stdout)
        else:
            custom = run_ps(entry, "-PrepareOnly")
        self.assertEqual(custom.returncode, 0, custom.stdout + custom.stderr)
        self.assertIn(
            f"Buildings: {expected - 10 - hide} | Polygons: {masks - 6} | Hidden: {hide}", custom.stdout
        )
        custom_scene = next((root / "Variants").iterdir()) / "PackageSources" / "scene"
        for group, want in [("raffles", True), ("ming", False), ("ftz", False), ("cargo", True)]:
            for kind in ("buildings", "exclude"):
                f = f"sh24_{kind}_{group}.xml"
                self.assertEqual((custom_scene / f).is_file(), want)
                self.assertEqual((original / f).is_file(), group != "raffles")
        slots = {location_id(i) for i in [included, omitted]}
        placements = 0
        for f in custom_scene.glob("sh24_buildings_*.xml"):
            objects = ET.parse(f).getroot()
            self.assertFalse(any(item.get("instanceId") in slots for item in objects))
            placements += len(objects)
        self.assertEqual(placements, expected - 10 - hide)
        n = 0
        for entry_cfg in index["files"]:
            file = entry_cfg["path"]
            if not file.endswith(".gltf"):
                continue
            a = json.loads((root / file).read_bytes())
            b = json.loads((custom_scene.parents[1] / file).read_bytes())
            source = a["materials"][0].pop("emissiveFactor")
            scaled = b["materials"][0].pop("emissiveFactor")
            self.assertEqual(a, b)
            factor = min(gain / 100, 1 / max(source))
            self.assertLessEqual(max(scaled), 1)
            self.assertLess(max(abs(v * factor - w) for v, w in zip(source, scaled, strict=True)), 1e-8)
            n += 1
        self.assertIn(f"Adjusted {n} glTF files", custom.stdout)
        all_on = run_ps(entry, "-PrepareOnly", "-All")
        self.assertEqual(all_on.returncode, 0, all_on.stdout + all_on.stderr)
        self.assertIn(f"Buildings: {expected} | Polygons: {masks} | Hidden: 0", all_on.stdout)
        self.assertEqual(len(list((root / "Variants").iterdir())), 2)
        result = run_ps(entry, "-CheckOnly")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        print(custom.stdout.strip().split("SDK project:")[0].replace(str(root), "<project>"))
