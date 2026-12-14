"""Small original stroke alphabet for illuminated rooftop signs.

Draw outlines in the vertical facade plane. No font files, alpha cards or
mirrored back faces. A separate edge is used for the opposite elevation.
"""

import functools
import math

import mapbox_earcut as earcut
import numpy as np
import shapely as s

from .mesh import shape_rings, uvbox

# A ten-unit baseline grid, origin at the lower left.
LETTERS = {
    "A": [[(0, 0), (4.3, 10), (5.7, 10), (10, 0)], [(2, 4), (8, 4)]],
    "I": [[(5, 0), (5, 10)]],
    "T": [[(0, 10), (10, 10)], [(5, 10), (5, 0)]],
    "H": [[(1, 0), (1, 10)], [(9, 0), (9, 10)], [(1, 5), (9, 5)]],
    "E": [[(10, 10), (1, 10), (1, 0), (10, 0)], [(1, 5), (8.5, 5)]],
    "N": [[(1, 0), (1, 10), (9, 0), (9, 10)]],
    "O": [
        [
            (3, 0),
            (1.4, 1),
            (0.6, 3),
            (0.6, 7),
            (1.4, 9),
            (3, 10),
            (7, 10),
            (8.6, 9),
            (9.4, 7),
            (9.4, 3),
            (8.6, 1),
            (7, 0),
            (3, 0),
        ]
    ],
    "R": [[(1, 0), (1, 10), (7, 10), (8.7, 9), (9, 7.6), (8.7, 6), (7, 5), (1, 5)], [(5.5, 5), (9.7, 0)]],
    "B": [
        [(1, 0), (1, 10), (7, 10), (8.7, 9), (8.7, 6.1), (7, 5), (1, 5)],
        [(7, 5), (9.1, 4), (9.1, 1.4), (7, 0), (1, 0)],
    ],
    "U": [[(0.8, 10), (0.8, 2.5), (1.6, 1), (3.2, 0), (6.8, 0), (8.4, 1), (9.2, 2.5), (9.2, 10)]],
    "D": [[(1, 0), (1, 10), (6, 10), (8.5, 8.8), (9.6, 6.5), (9.6, 3.5), (8.5, 1.2), (6, 0), (1, 0)]],
    "S": [
        [
            (9, 9.2),
            (7.2, 10),
            (3, 10),
            (0.8, 8.6),
            (0.8, 6.9),
            (2.4, 5.7),
            (7.4, 4.5),
            (9, 3.3),
            (9, 1.6),
            (7, 0),
            (2.7, 0),
            (0.5, 0.9),
        ]
    ],
    "C": [
        [
            (9.4, 8.3),
            (7.1, 10),
            (3.8, 10),
            (1.6, 8.9),
            (0.6, 6.6),
            (0.6, 3.4),
            (1.6, 1.1),
            (3.8, 0),
            (7.1, 0),
            (9.4, 1.7),
        ]
    ],
    "北": [
        [(0, 6.4), (3.4, 6.4)],
        [(3.5, 10), (3.5, 0)],
        [(0, 1.8), (3.5, 3.2)],
        [(6, 10), (6, 1.6), (6.6, 0.8), (9.1, 0.8), (9.8, 1.6), (9.8, 3.4)],
        [(9.5, 7.6), (6, 5.2)],
    ],
    "外": [
        [(2.9, 10), (1.7, 6.8), (0, 4.7)],
        [(2.3, 8), (5, 8), (4.4, 4.7), (3, 2.4), (0.5, 0.3)],
        [(1.3, 6), (3.8, 4)],
        [(6.6, 10), (6.6, 0)],
        [(6.6, 6.6), (10, 4.1)],
    ],
    "滩": [
        [(0.3, 9.5), (1.7, 8.4)],
        [(0, 6.7), (1.35, 5.7)],
        [(1.6, 4), (0.3, 0.6)],
        [(2.15, 8), (4.3, 8), (3.95, 5), (3.15, 2.45), (1.9, 0.4)],
        [(2.1, 6.75), (4.7, 1.3)],
        [(6.25, 10), (5.5, 7.6), (4.5, 6)],
        [(5.55, 7.6), (5.55, 0.1)],
        [(7.1, 10), (7.95, 8.15)],
        [(5.7, 7.8), (10, 7.8)],
        [(7.9, 7.8), (7.9, 0.7)],
        [(5.6, 5.5), (9.7, 5.5)],
        [(5.55, 3.1), (9.7, 3.1)],
        [(5.6, 0.75), (10, 0.75)],
    ],
}


@functools.lru_cache(None)
def glyph(ch):
    width = 0.41 if ch == "滩" else 0.56 if ord(ch) > 127 else 0.93
    paths = [s.LineString(pts).buffer(width, cap_style="square", join_style="bevel") for pts in LETTERS[ch]]
    geom = s.set_precision(s.union_all(paths), 0.02).simplify(0.04)
    parts = []
    for poly in s.get_parts(geom):
        rings = shape_rings(poly)
        verts = np.array([p for ring in rings for p in ring], float)
        idx = earcut.triangulate_float64(verts, np.cumsum(list(map(len, rings)), dtype="u4"))
        tri = verts[idx.reshape(-1, 3)]
        valid = s.area(s.polygons(tri)) > 0.001
        parts.append((verts, idx.reshape(-1, 3)[valid].ravel(), rings))
    return parts


def letters(m, text, start, end, z, h, offset, mat=32, depth=0.09):
    if m.lod == 2:
        return
    u, v, r, b = uvbox(mat)
    front = [((u + r) / 2, (v + b) / 2)]
    side = [uvbox(19)[:2]] * 4
    x, y = start
    axis = (end[0] - x, end[1] - y)
    width = math.hypot(*axis)
    ex, ey = axis[0] / width, axis[1] / width
    norm = (ey, -ex, 0)
    pitch = width / len(text)
    for j, ch in enumerate(text):
        if ch == " ":
            continue

        def point(p, delta):
            a = (j + 0.135 + 0.073 * p[0]) * pitch
            return x + ex * a + ey * delta, y + ey * a - ex * delta, z + p[1] * h / 10

        for vs, idx, rings in glyph(ch):
            m.face([point(p, offset) for p in vs], front * len(vs), idx, norm)
            if not m.lod and depth > 0:
                for ring in rings:
                    for p, q in zip(ring, ring[1:] + ring[:1]):
                        m.face(
                            [
                                point(p, offset - depth),
                                point(q, offset - depth),
                                point(q, offset),
                                point(p, offset),
                            ],
                            side,
                        )


def north_bund(m, d, h):
    # On the street face, small Chinese characters and THE are stacked beside
    # the two larger lines. At the entrance the Chinese block is on the right.
    for face in (1, -1):
        y = -face * d / 2

        def line(text, a, b, z, height):
            letters(m, text, (face * a, y), (face * b, y), h + z, height, 0.60, depth=0.17)

        if face == 1:
            line("北外滩", -0.6, 6.4, -3.18, 1.78)
            line("THE", 0.00, 6.42, -4.98, 1.16)
            line("NORTH", 6.85, 18.5, -4.90, 2.27)
            line("BUND", 9.0, 18.5, -8.02, 2.25)
        else:
            line("NORTH", -18.5, -6.85, -4.90, 2.27)
            line("BUND", -16.2, -6.85, -8.02, 2.25)
            line("北外滩", -6.40, 0.6, -3.26, 1.78)
            line("THE", -6.55, -0.65, -5.02, 1.18)
