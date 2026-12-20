"""Exercise the approach filter on the repository snapshot, without an SDK."""

import unittest

import numpy as np
import shapely as s

from tools.approach import read_data, select


class ApproachTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = dict(np.load("data/sites.npz"))
        cls.models = read_data("models")
        cls.base = np.asarray(read_data("approach-base")) - 1
        cls.ids, cls.report = select(cls.data, cls.models)
        cls.xy = cls.data["center"][cls.base]
        cls.keep = np.isin(cls.base, cls.ids)

    def test_budget_and_skyline(self):
        self.assertEqual(len(self.ids), len(self.base) // 2)
        self.assertEqual(self.keep.sum(), len(self.ids))
        self.assertEqual(np.count_nonzero(self.data["group"][self.ids]), 50)
        self.assertEqual(self.report["outlines"], [1190, 1190])
        self.assertEqual(self.report["height_90m"], [1020, 1020])
        self.assertTrue(np.array_equal(select(self.data, self.models)[0], self.ids))
        rates = [new / old for old, new in self.report["outside_m"].values()]
        self.assertTrue(all(a > b for a, b in zip([1] + rates, rates)))

    def test_all_runway_directions(self):
        directions = 0
        for code, ap in read_data("boundary")["airports"].items():
            inside = s.intersects_xy(s.from_geojson(ap["zone"]), *self.xy.T)
            self.assertTrue(self.keep[inside].all(), code)
            for pair in np.asarray(ap["ends"]):
                for start, end in (pair, pair[::-1]):
                    axis = (start - end) / np.linalg.norm(start - end)
                    delta = self.xy - start
                    along = delta @ axis
                    across = abs(delta @ [-axis[1], axis[0]])
                    fan = (along >= 0) & (along <= 9000) & (across <= 1280 + along * 1820 / 9000)
                    self.assertTrue(self.keep[fan].all(), code)
                    directions += 1
        self.assertEqual(directions, 14)
