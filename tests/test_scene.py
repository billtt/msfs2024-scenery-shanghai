"""Regression checks that run from the source ZIP, without raw maps, SDK or simulator."""

import csv
import json
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import shapely as s

from shanghai.buildings import generate
from shanghai.check import check_gltf
from shanghai.geo import ll, xy
from shanghai.lighting import PROFILES, tint
from shanghai.mesh import Mesh, tile
from shanghai.sdk import DATA, LIB, LODS, PACKAGE, guid, library, polygon, project, read
from shanghai.spatial import load_positions


class Shanghai(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = read("models.json.gz")
        cls.stats = json.loads((DATA / "stats.json").read_bytes())
        cls.details = json.loads((DATA / "details.json").read_bytes())
        with np.load(DATA / "sites.npz", allow_pickle=False) as sites:
            cls.sites = dict(sites)
        border = read("boundary.json.gz")
        cls.ring = s.Polygon(border["ring"])
        cls.border = s.from_geojson(border["coverage"])
        cls.airports = border["airports"]
        cls.guards = s.from_geojson(border["guards"])
        cls.focus = json.loads((DATA / "focus.json").read_bytes())
        cls.protected = s.from_geojson(border["protected"])
        s.prepare(cls.border)

    def test_spatial_round_trip(self):
        centers = self.sites["center"]
        np.testing.assert_allclose(xy(ll(centers)), centers, atol=1e-6, rtol=0)
        self.assertAlmostEqual(self.ring.area / 1e6, self.stats["s20_km2"], places=3)
        self.assertAlmostEqual(self.border.area / 1e6, self.stats["coverage_envelope_km2"], places=3)
        self.assertEqual(
            int(s.contains_xy(self.ring, *centers.T).sum()), self.stats["districts"]["S20"]["placements"]
        )
        self.assertTrue(s.contains_xy(self.border, *centers.T).all())
        self.assertEqual(len(self.protected), self.stats["keepouts"])
        self.assertFalse(s.STRtree(self.protected).query(s.points(centers), predicate="intersects").size)

    def test_coverage_and_density(self):
        r = self.sites
        self.assertEqual(len(r["model"]), self.stats["placements"])
        self.assertEqual(int(r["lite"].sum()), self.stats["lite_placements"])
        self.assertTrue(np.all(np.isfinite(np.column_stack(list(r.values())))))
        self.assertEqual(set(r["model"]), set(range(len(self.models))))
        self.assertEqual(len({guid(m["key"]) for m in self.models}), len(self.models))
        self.assertTrue((r["scale"] > 0).all())
        self.assertTrue((r["scale"] <= 2.25).all())
        expected = np.asarray(["rings" in m for m in self.models])[r["model"]]
        self.assertEqual(int(expected.sum()), self.stats["unique_models"])
        self.assertTrue(r["lite"][expected].all())
        dims = np.array([m["dims"] for m in self.models])[r["model"]] * r["scale"][:, None]
        np.testing.assert_array_equal(
            r["lite"], expected | (dims[:, 2] >= 16) | (dims[:, 0] * dims[:, 1] >= 225)
        )
        self.assertTrue(np.all(np.isin(r["source"], np.arange(8))))
        # The two preview areas must be populated in both variants. A low-rise
        # area should show a materially stronger difference than the tower view.
        fractions = []
        for pos in ([121.5134, 31.217], [121.452186, 31.213093]):
            nearby = np.linalg.norm(r["center"] - xy(pos), axis=1) < 350
            self.assertGreater(int(r["lite"][nearby].sum()), 30)
            fractions.append(r["lite"][nearby].mean())
        self.assertGreater(fractions[0] - fractions[1], 0.15)

    def test_landmark_exclusion(self):
        with (DATA / "keepouts.csv").open(encoding="utf-8") as file:
            zones = {k["name"]: k for k in csv.DictReader(file)}
        tree = s.STRtree(self.protected)
        landmarks = [
            "上海中心大厦",
            "上海环球金融中心",
            "金茂大厦",
            "东方明珠",
            "环球港双子塔",
            "白玉兰广场（金光中心）",
            "张江科学之门东",
            "张江科学之门西",
        ]
        for name in landmarks:
            place = zones[name]
            point = s.Point(xy([float(place["longitude"]), float(place["latitude"])]))
            self.assertTrue(
                tree.query(point.buffer(float(place["radius_m"]) - 0.02), predicate="within").size, name
            )

    def test_masks(self):
        for variant in ["full", "lite"]:
            with self.subTest(variant=variant):
                shapes = [s.Polygon(q) for q in read(variant + ".json.gz")]
                self.assertEqual(len(shapes), self.stats[variant + "_mask_count"])
                self.assertFalse(s.STRtree(self.protected).query(shapes, predicate="intersects").size)
                self.assertTrue(s.within(shapes, self.border).all())
                self.assertTrue(s.is_valid(shapes).all())
                self.assertFalse(s.is_ccw(s.get_exterior_ring(shapes)).any())
                centers = self.sites["center"]
                if variant == "lite":
                    centers = centers[self.sites["lite"]]
                hits = s.STRtree(shapes).query(s.points(centers), predicate="intersects")[0]
                self.assertEqual(len(np.unique(hits)), len(centers))
                node = ET.fromstring(polygon(ll(shapes[0].exterior.coords[:-1]), "sample"))
                names = {a.get("name") for a in node.findall("Attribute")}
                self.assertEqual(
                    names,
                    {"UniqueGUID", "ExcludeDetectedBuildings", "ExcludeOSMBuildings", "ExcludeMSBuildings"},
                )

    def test_unique_profiles(self):
        special = {str(m["source_id"]): m for m in self.models if m.get("detail")}
        self.assertEqual(set(special), set(self.details))
        for ref, meta in self.details.items():
            o = special[ref]
            self.assertEqual([o["label"], o["family"], o["detail"]], meta[:3])
            self.assertTrue(s.Polygon(o["rings"][0], o["rings"][1:]).is_valid)
            if meta[3]:
                self.assertEqual(meta[3], o["floors"])
            if len(meta) > 4:
                self.assertEqual(meta[4], o["dims"][2])
        for variant in ("quay", "riverside", "gascogne", "cozy", "baodi", "yangtze", "marine", "ruihua"):
            self.assertIn(variant, {m["detail"] for m in special.values()})

    def test_minimal_sdk(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project(root, "full")
            package = ET.parse(root / "PackageDefinitions" / (PACKAGE + ".xml"))
            self.assertIn("BGL", [node.text for node in package.findall("AssetGroups/AssetGroup/Type")])
            selected = [m for m in self.models if m.get("detail") or m.get("focus")]
            library(root, selected, 0.65)
            for m in selected:
                d = root / "PackageSources" / LIB / m["key"]
                lods = ET.parse(d / (m["key"] + ".xml")).findall("LODS/LOD")
                self.assertEqual(tuple(float(q.attrib["minSize"]) for q in lods), LODS)
                for q in lods:
                    gltf = d / q.get("ModelFile")
                    check_gltf(gltf)
                    self.assertEqual(
                        json.loads(gltf.read_bytes())["materials"][0]["emissiveFactor"],
                        tint(m["light"], 0.65),
                    )
            from PIL import Image

            from shanghai.atlas import FILES

            with Image.open(root / "PackageSources" / LIB / "texture" / FILES[1]) as texture:
                x, y, size = tile(32)
                self.assertGreater(min(texture.getpixel((x + size // 2, y + size // 2))), 225)
                x, y, size = tile(19)
                self.assertEqual(max(texture.getpixel((x + size // 2, y + size // 2))), 0)

    def test_airfields_and_approaches(self):
        points = s.points(self.sites["center"])
        for code, n in (("ZSSS", 2), ("ZSPD", 5)):
            region = self.airports[code]
            protected = s.from_geojson(region["airfield"])
            zone = s.from_geojson(region["zone"])
            self.assertFalse(s.intersects(protected, points).any())
            rows = s.within(points, zone)
            self.assertEqual(int(rows.sum()), self.stats["districts"][code]["placements"])
            self.assertGreater(int((rows & (self.sites["group"] > 0)).sum()), 10)
            self.assertEqual(len(region["ends"]), n)
            for a, b in np.asarray(region["ends"]):
                direction = (b - a) / np.linalg.norm(b - a)
                for tip in (a - direction * 8900, b + direction * 8900):
                    self.assertTrue(zone.contains(s.Point(tip)))

    def test_pudong_homes(self):
        rows = self.sites
        rural = np.array([m["family"] == "village" for m in self.models])[rows["model"]]
        self.assertEqual(int(rural.sum()), self.stats["homesteads"]["locations"])
        self.assertTrue((rows["ids"][rural] < 0).all())
        self.assertTrue((rows["source"][rural] == 6).all())
        self.assertTrue(
            s.contains_xy(s.from_geojson(self.airports["ZSPD"]["zone"]), *rows["center"][rural].T).all()
        )
        max_height = np.zeros(len(self.models))
        for j in np.unique(rows["model"][rural]):
            model = self.models[j]
            self.assertLessEqual(model["floors"], 3)
            for lod in range(3):
                v, _ = generate(model, lod)
                limit = np.asarray(model["dims"][:2]) / 2
                self.assertTrue((np.max(np.abs(v[:, [0, 2]]), 0) <= limit + 0.001).all(), model["key"])
                max_height[j] = max(max_height[j], v[:, 1].max())
        heights = rows["scale"] * max_height[rows["model"]]
        self.assertLess(heights[rural].max(), 13)
        near = np.linalg.norm(rows["center"] - [26564, -4627], axis=1) < 185
        self.assertGreater((near & rural).sum(), 28)
        self.assertLess(max(heights[near]), 14)

    def test_switchable_groups(self):
        r = self.sites
        self.assertEqual(self.focus["samscene"], ["raffles"])
        self.assertTrue(r["lite"][r["group"] > 0].all())
        # Numeric hides address a contiguous prefix. Group members can be
        # interleaved (e.g. new bays added after the hotel additions).
        start = len(r["group"]) - len(self.focus["features"])
        self.assertTrue((r["group"][:start] == 0).all())
        expected = [list(self.focus["groups"]).index(row[0]) + 1 for row in self.focus["features"]]
        np.testing.assert_array_equal(r["group"][start:], expected)
        for mode in ("full", "lite"):
            masks = [s.Polygon(q) for q in read(mode + ".json.gz")]
            start = len(masks) - sum(self.stats["group_masks"].values())
            self.assertFalse(s.STRtree(self.guards).query(masks[:start], predicate="intersects").size)
            for group_id, key in enumerate(self.focus["groups"], 1):
                end = start + self.stats["group_masks"][key]
                subset = masks[start:end]
                self.assertTrue(s.within(subset, self.guards[group_id - 1]).all())
                hit = s.STRtree(subset).query(s.points(r["center"]), predicate="intersects")[0]
                np.testing.assert_array_equal(np.unique(hit), np.flatnonzero(r["group"] == group_id))
                start = end
            self.assertEqual(start, len(masks))

    def test_focus_geometry(self):
        r = self.sites
        footprints = []
        for index in np.flatnonzero(r["group"]):
            model = self.models[r["model"][index]]
            self.assertIn(model["group"], self.focus["groups"])
            v, t = load_positions(None, model)
            a = float(r["angle"][index])
            co, si = np.cos(a), np.sin(a)
            v = (v @ [[co, si], [-si, co]]) * r["scale"][index] + r["center"][index]
            proj = s.polygons(v[t])
            roof = s.union_all(proj[s.area(proj) > 0.002], grid_size=0.015)
            self.assertLess(roof.difference(self.guards[r["group"][index] - 1]).area, 5, model["key"])
            self.assertFalse(s.intersects(roof, self.protected).any())
            for earlier in footprints:
                if roof.intersects(earlier):
                    self.assertLess(roof.intersection(earlier).area, 0.2, model["key"])
            footprints.append(roof)
        self.assertEqual(len(footprints), len(self.focus["features"]))

    def test_lighting_and_windows(self):
        r = self.sites
        light = np.array([m["light"] for m in self.models])[r["model"]]
        self.assertEqual(set(light), set(range(len(PROFILES))))
        self.assertEqual(np.bincount(light).tolist(), self.stats["materials"])
        rows = [m for m in self.models if m.get("focus") == "ming"]
        self.assertEqual(len({m["light"] for m in rows}), 7)

        # Two rows of similarly oriented flats cannot inadvertently share a
        # pattern. The LOD1 walls with identical dimensions keep LOD0 UVs.
        def pattern(lod, offset):
            m = Mesh(lod, 5697)
            m.wall((offset, 4), (offset + 18, 4), 0, 18, 1, 6)
            return np.array(m.vertices)[:, 6:]

        np.testing.assert_array_equal(pattern(0, 0), pattern(1, 0))
        self.assertFalse(np.array_equal(pattern(0, 0), pattern(0, 20)))
        variants = [m for m in self.models if "base" in m]
        self.assertEqual(len(variants), self.stats["lighting_variants"])
        different = 0
        for m in variants:
            base = self.models[m["base"]]
            self.assertNotEqual(base["light"], m["light"])
            self.assertNotEqual(base["window"], m["window"])
            v, t = generate(m, 0)
            v0, t0 = generate(base, 0)
            np.testing.assert_array_equal(t, t0)
            np.testing.assert_array_equal(v[:, :6], v0[:, :6])
            different += int(not np.array_equal(v[:, 6:], v0[:, 6:]))
        self.assertGreater(different, 0.95 * len(variants))

    def test_triangle_winding_and_lods(self):
        for m in self.models:
            prev = (1 << 16, 1 << 20)
            for i in range(3):
                v, t = generate(m, i)
                self.assertTrue(len(v) < prev[0] and len(t) < prev[1], m["key"])
                if i == 2:
                    self.assertLessEqual(len(v), 150)
                self.assertLess(t.max(), len(v))
                prev = len(v), len(t)
                tri = v[t, :3]
                cross = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
                self.assertTrue(np.all((cross * v[t[:, 0], 3:6]).sum(axis=1) > 1e-8), m["key"])
                self.assertTrue(np.all(np.isfinite(v)))
                self.assertTrue(((v[:, 6:] >= 0) & (v[:, 6:] <= 1)).all())


class Neighbours(unittest.TestCase):
    def test_aligned_nearby_apartments(self):
        try:
            from shanghai.estates import adjusted_heights
        except ModuleNotFoundError as e:
            if e.name == "scipy":
                self.skipTest("Optional geo dependencies not installed")
            raise
        # Parallel orientation modulo 180 degrees. A perpendicular row, a
        # dissimilar high-rise and an isolated building must keep their priors.
        coords = np.array([[0, 0], [52, 0], [102, 0], [48, 35], [91, 50], [720, 500]])
        angles = np.deg2rad([-89, 89, 89, 0, -89, 89])
        prior = np.array([17, 14, 19, 16, 78, 11.0], float)
        observed = np.array([18.0, 0, 18.0, 0, 0, 0])
        guesses, changed, _ = adjusted_heights(
            coords,
            np.full(6, 42),
            np.full(6, 12),
            angles,
            np.ones(6),
            prior,
            np.ones(6, bool),
            observed,
            prior,
        )
        np.testing.assert_array_equal(changed, [1])
        np.testing.assert_allclose(guesses, [17, 18, 19, 16, 78, 11])
