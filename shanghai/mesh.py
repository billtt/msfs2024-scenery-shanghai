"""Low-poly meshes. Construction coordinates are east, north, up (metres).
All faces share one material, one indexed triangle primitive and one node.
"""

import math
import random

import mapbox_earcut as earcut
import numpy as np
import shapely as s

from .atlas import PAD, PITCH, SIDE, SIZE, TILE, extra_cell


def tile(i):
    """A whole atlas tile, or a small trim panel starting at index 16."""
    if i < 16:
        return (i % 4) * TILE + PAD, (i // 4) * TILE + PAD, SIDE
    if 16 <= i <= 19:
        return 3 * TILE + PAD + (i - 16) * 120 + 12, 3 * TILE + PAD + 9, 44
    if i >= 32:
        x, y = extra_cell(i - 32)
        return 3 * TILE + PAD + x + 8, 3 * TILE + PAD + y + 8, 44
    if i in (27, 31):
        raise ValueError("Reserved trim")
    i -= 16
    return 3 * TILE + PAD + (i % 4) * 120 + 9, 3 * TILE + PAD + (i // 4) * 120 + 9, 102


def uvbox(i):
    x, y, a = tile(i)
    return (x + 1) / SIZE, (y + 1) / SIZE, (x + a - 1) / SIZE, (y + a - 1) / SIZE


def rect(w, d, x=0, y=0):
    return [(x - w / 2, y - d / 2), (x + w / 2, y - d / 2), (x + w / 2, y + d / 2), (x - w / 2, y + d / 2)]


def clipcorners(w, d, fraction):
    a, b, r = w / 2, d / 2, min(w, d) * fraction
    return [
        (-a + r, -b),
        (a - r, -b),
        (a, -b + r),
        (a, b - r),
        (a - r, b),
        (-a + r, b),
        (-a, b - r),
        (-a, -b + r),
    ]


def resize(r, sx, sy):
    return [(x * sx, y * sy) for x, y in r]


def shape_rings(p):
    p = s.orient_polygons(p)
    return [list(r.coords)[:-1] for r in [p.exterior, *p.interiors]]


class Mesh:
    def __init__(self, lod, seed):
        self.lod = lod
        self.seed = seed
        self.window = seed
        self.rng = random.Random(seed)
        self.vertices = []
        self.tris = []

    def face(self, xyz, uv, indices=None, normal=None):
        n = len(self.vertices)
        if normal is None:
            p, q, r = xyz[:3]
            ax, ay, az = q[0] - p[0], q[1] - p[1], q[2] - p[2]
            bx, by, bz = r[0] - p[0], r[1] - p[1], r[2] - p[2]
            nx, ny, nz = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
            length = math.sqrt(nx * nx + ny * ny + nz * nz)
            if length < 1e-8:
                return
            normal = (nx / length, ny / length, nz / length)
        nx, ny, nz = normal
        for (x, y, z), (u, v) in zip(xyz, uv, strict=True):
            # Right-handed glTF Y-up, compass bearing is clockwise about up.
            self.vertices.append((x, z, -y, nx, nz, -ny, u, v))
        if indices is None:
            indices = (0, 1, 2) if len(xyz) == 3 else (0, 1, 2, 0, 2, 3)
        self.tris.extend(n + int(i) for i in indices)

    def panel(self, p, q, z0, z1, uv):
        x, y = p
        xx, yy = q
        u, v, right, bottom = uv
        self.face(
            [(x, y, z0), (xx, yy, z0), (xx, yy, z1), (x, y, z1)],
            [(u, bottom), (right, bottom), (right, v), (u, v)],
        )

    def wall(self, p, q, z0, z1, mat, floors=1):
        dx, dy = q[0] - p[0], q[1] - p[1]
        dist = math.hypot(dx, dy)
        if dist < 0.01 or z1 - z0 < 0.001:
            return
        if mat >= 12 or dist < 1.35:
            self.panel(p, q, z0, z1, uvbox(mat if mat >= 12 else 17))
            return
        x, y, _ = tile(mat)
        bays = max(1, round(dist / (3.12 if mat not in (8, 9, 11) else 3.8)))
        floors = max(floors, 1)
        # Split long walls at integer floor/bay boundaries. The sim clamps
        # samplers, so UVs must always remain inside the selected atlas tile.
        nc = math.ceil(bays / 13) if self.lod == 0 or self.lod == 1 and mat <= 6 else 1
        nr = math.ceil(floors / 13) if self.lod < 2 else 1
        # Derive atlas crops from wall direction rather than mesh traversal
        # order, so removing nearby detail cannot re-roll the facade.
        # Two parallel balcony stacks may face the same way. Include the
        # position along the facade to keep the two flats independent.
        bearing = round(math.atan2(dy, dx) * 32 / math.pi) % 64
        along = round(((p[0] + q[0]) * dx + (p[1] + q[1]) * dy) / (4 * dist))
        base_z = 0 if z0 < 1 else round(z0)
        seed = self.window * 637 + mat * 2081 + bearing * 737 + base_z * 432 + along * 4919
        for j in range(nr):
            a, b = round(floors * j / nr), round(floors * (j + 1) / nr)
            bottom = z0 + (z1 - z0) * a / floors
            top = z0 + (z1 - z0) * b / floors
            ny = min(16, b - a)
            for i in range(nc):
                left_bay, r = round(bays * i / nc), round(bays * (i + 1) / nc)
                nx = min(16, r - left_bay)
                dice = random.Random(int(seed + 3307 * i + 7919 * j))
                flip = dice.random() < 0.5
                u = x + PITCH * dice.randint(0, 16 - nx)
                v = y + PITCH * dice.randint(0, 16 - ny)
                uv = (
                    (u + 0.55) / SIZE,
                    (v + 0.55) / SIZE,
                    (u + PITCH * nx - 0.55) / SIZE,
                    (v + PITCH * ny - 0.55) / SIZE,
                )
                if flip:
                    uv = (uv[2], uv[1], uv[0], uv[3])
                self.panel(
                    (p[0] + dx * left_bay / bays, p[1] + dy * left_bay / bays),
                    (p[0] + dx * r / bays, p[1] + dy * r / bays),
                    bottom,
                    top,
                    uv,
                )

    def walls(self, rings, lo, hi, mat, floors=1, end=None):
        for ring in rings:
            for j, p in enumerate(ring):
                self.wall(
                    p, ring[(j + 1) % len(ring)], lo, hi, end if end is not None and j % 2 else mat, floors
                )

    def cap(self, rings, z, mat=14):
        coords = [p for r in rings for p in r]
        if len(rings) == 1 and len(coords) == 4 and s.Polygon(coords).equals(s.Polygon(coords).convex_hull):
            idx = (0, 1, 2, 0, 2, 3)
        else:
            idx = earcut.triangulate_float64(
                np.asarray(coords, "f8"), np.cumsum(list(map(len, rings)), dtype="u4")
            )
        x0 = min(p[0] for p in coords)
        y0 = min(p[1] for p in coords)
        w = max(p[0] for p in coords) - x0
        d = max(p[1] for p in coords) - y0
        u, v, r, b = uvbox(mat)
        uvs = [(u + (r - u) * (x - x0) / w, b - (b - v) * (y - y0) / d) for x, y in coords]
        self.face([(x, y, z) for x, y in coords], uvs, idx, (0, 0, 1))

    def block(self, x, y, w, d, lo, hi, mat=17, roof=25, floors=1, end=None):
        if min(w, d, hi - lo) < 0.02:
            return
        rings = [rect(w, d, x, y)]
        self.walls(rings, lo, hi, mat, floors, end)
        self.cap(rings, hi, roof)

    def rib(self, p, q, width, z0, z1, mat, cap=25):
        # A closed projecting fin or cornice following an arbitrary facade.
        dx, dy = q[0] - p[0], q[1] - p[1]
        length = math.hypot(dx, dy)
        if length < 0.02:
            return
        nx, ny = dy / length, -dx / length
        a = (p[0] + nx * width, p[1] + ny * width)
        b = (q[0] + nx * width, q[1] + ny * width)
        self.wall(p, a, z0, z1, mat)
        self.wall(a, b, z0, z1, mat)
        self.wall(b, q, z0, z1, mat)
        self.cap([[p, a, b, q]], z1, cap)

    def slope(self, w, d, lo, hi, mat, hip, side=17, x=0, y=0, ridge=None):
        a, b, c, e = [(*p, lo) for p in rect(w, d, x, y)]
        inset = min(w * 0.38, d * 0.44) * hip
        left_ridge = (x - w / 2 + inset, y, hi)
        r = (x + w / 2 - inset, y, hi)
        u, v, ur, vb = uvbox(mat)
        if mat in (12, 13):
            if self.seed % 5 in (0, 2, 3):
                v += 256 / SIZE
            else:
                vb -= 252 / SIZE
        t = inset / w * (ur - u)
        uv = [(u, vb), (ur, vb), (ur - t, v), (u + t, v)]
        self.face([a, b, r, left_ridge], uv)
        self.face([c, e, left_ridge, r], uv)
        if not hip:
            u, v, ur, vb = uvbox(side)
        tri = [(u, vb), (ur, vb), ((u + ur) / 2, v)]
        self.face([b, c, r], tri)
        self.face([e, a, left_ridge], tri)
        if self.lod == 0:
            trim = side if ridge is None else ridge
            self.block(
                x,
                y,
                w - 2 * inset + (0.06 if ridge is None else 0.02),
                0.22,
                hi - 0.07,
                hi + 0.1,
                trim,
                trim,
            )

    def boxroof(self, w, d, z, kind=0):
        # Lift overruns, vent risers, roof equipment, water tanks and solar collectors.
        if self.lod == 2:
            return
        a = min(0.35 * w, 9.5)
        b = min(0.37 * d, 6.6)
        off = (0.1 if self.seed % 2 else -0.12) * d
        tall = kind in (1, 2)
        h = min(3.65 if tall else 2.05, 0.16 * z)
        self.block(0, off, a, b, z, z + h, 18 if kind == 2 else 17, 25)
        if self.lod:
            return
        self.block(0, off, a * 0.74, b * 0.68, z + h, z + h + 0.45, 19, 26)
        if kind == 2:
            for i in (-1, 1):
                self.block(w * i * 0.29, 0, w * 0.12, d * 0.36, z, z + 1.05, 19, 22)
                self.block(w * i * 0.29, 0, w * 0.10, d * 0.34, z + 1.05, z + 1.32, 18, 25)
        else:
            self.block(-w * 0.315, -d * 0.08, w * 0.12, d * 0.35, z, z + 0.92, 17, 24)
            self.block(w * 0.31, off, w * 0.10, d * 0.19, z, z + min(h * 1.4, 2.9), 22, 25)

    def finish(self):
        return np.array(self.vertices, dtype="<f4"), np.array(self.tris, dtype="<u2").reshape(-1, 3)
