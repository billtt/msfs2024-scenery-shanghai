"""Architectural profiles for North Bund, in each site's east/north frame."""

import math
import random

import numpy as np
import shapely as s

from .architecture import (
    beam,
    edges,
    fins,
    ledge,
    outline,
    panel,
    polygon,
    prism,
    reduced,
    resize,
    ring,
    rooftop,
    rounded,
    shift,
    strip,
    taper,
)
from .atlas import MATERIALS, PITCH, SIZE, tenants
from .mesh import rect, shape_rings, tile, uvbox
from .signage import letters, north_bund


def lions(m, o):
    # Two square, limestone-framed towers set at opposite ends of the
    # three-storey retail base, with an open planted court between them.
    lot = polygon(
        [
            (-69, -14),
            (-64, -21),
            (3, -21),
            (3, -16),
            (68, -16),
            (68, 23),
            (-4, 23),
            (-4, 17),
            (-59, 17),
            (-69, 6),
        ]
    )
    if m.lod == 2:
        prism(m, lot, -1.6, 14, 9, 3)
        for x, y in ((-42, -2), (48, 3)):
            prism(m, polygon(rect(34, 34, x, y)), 14, 85, 9, 18)
        return
    prism(m, lot, -1.55, 13.3, 9, 3, 37)
    ledge(m, lot, 13.15, 0.77, 16, 0.49)
    prism(m, resize(lot, 0.98, 0.95), 13.92, 14.05, 17, 1, 37)
    for x, y in ((-42, -1.9), (48.4, 3.5)):
        body = polygon(rect(35.8, 35.5, x, y))
        crown = polygon(rect(33.0, 32.9, x, y))
        prism(m, body, 14, 74, 8, 15)
        prism(m, crown, 74, 84.2, 8, 3)
        ledge(m, crown, 83.6, 0.9, 16, 0.2)
        strip(m, body, 73.0, 0.9, 16, 0.42)
        fins(m, body, 14, 74, 5.1, 1.1, 0.32, 16, solid=not m.lod)
        if not m.lod:
            fins(m, crown, 74, 84.25, 4.72, 1.0, 0.28, 16)
            for j in range(1, 15):
                strip(
                    m,
                    body,
                    13.95 + 4 * j,
                    1.18 if j in (3, 9, 13) else 0.67,
                    16 if j in (3, 9, 13) else 39,
                    0.16,
                )
            for xx in (-1, 1):
                for yy in (-1, 1):
                    m.block(x + xx * 17.28, y + yy * 17.13, 1.95, 2.02, 14, 74.1, 16, 16)
            strip(m, crown, 83.1, 0.18, 33, 0.48)
            m.block(x, y + 1, 17.4, 13.5, 84.5, 86.2, 18, 22)
            for a in [-1, 0, 1]:
                m.block(x + 5 * a, y + 2, 3.5, 6.2, 86.2, 87.05, 25, 26)
        else:
            m.block(x, y, 16, 12, 84.5, 87, 18, 25)
    if m.lod == 0:
        fins(m, lot, 0, 13.5, 5.35, 1.20, 0.54, 16)
        strip(m, lot, 12.65, 0.20, 33, 0.39)
        for a, b, at, length in edges(lot):
            if length > 55:
                m.rib(at(0.33), at(0.65), 2.6, 4.3, 4.8, 19, 22)
                panel(m, at(0.33), at(0.65), 4.45, 4.65, 2.64, 33)
        for j in [-2, -1, 0, 1, 2]:
            m.block(j * 6.0, 1.7, 2.8, 17.9, 14.05, 14.25, 25, 25)


def lancet(m, x, y, z, w, h, surface, glass):
    """Paired pointed arcade with an actual recessed opening."""
    # Draw the recessed face, then front masonry between head and spandrel.
    m.wall((x - w / 2, y + 0.49), (x + w / 2, y + 0.49), z, z + h, glass)
    y0 = y + 0.5
    for sign in (-1, 1):
        points = [
            (x + sign * w * 0.5, y, z),
            (x + sign * w * 0.5, y, z + h * 0.56),
            (x + sign * w * 0.39, y, z + h * 0.76),
            (x, y, z + h),
        ]
        if sign == 1:
            points.reverse()
        for k, (a, b) in enumerate(zip(points, points[1:])):
            aa = (a[0], y0, a[2])
            bb = (b[0], y0, b[2])
            m.face([a, b, bb, aa], [uvbox(17)[:2]] * 4)
            if m.lod == 0:
                beam(m, a, b, 0.12, surface)
        for i in (1, 2):
            # Outer border quads have one pointed end. Triangulate on the diagonal.
            corners = [
                (x + sign * w * 0.5, y, z + h * 0.56),
                (x + sign * w * 0.39, y, z + h * 0.76),
                (x, y, z + h),
            ]
            a, b = corners[i - 1 : i + 1]
            tip = (x + sign * w * 0.5, y, z + h)
            xyz = [a, b, tip] if sign < 0 else [b, a, tip]
            m.face(xyz, [uvbox(surface)[:2]] * 3)


def lester(m, o):
    # The splayed teaching wings embrace the former garden. Six-storey
    # stair tower with vertical fins around a pale, ribbed domed roof.
    p = outline(o)
    if m.lod == 2:
        prism(m, reduced(p, 1.8, 13), -1.4, 14.3, 10, 3)
        m.block(1, 0, 28, 27, 14.3, 18.7, 10, 14, 1)
        prism(m, ring(13, 14, 7, 1, -11), 14.4, 29, 17, roof=16)
        return
    mid = polygon(rect(29, 29, 1, 1))
    prism(m, p, -1.1, 14.1, 10, 3)
    ledge(m, p, 13.85, 0.58, 16, 0.31)
    prism(m, mid, 14.3, 18.45, 10, 1)
    ledge(m, mid, 18.1, 0.60)
    tower = ring(13.5, 13.5, 16 if m.lod == 0 else 8, 1, -11.3, math.pi / 16)
    prism(m, tower, 4.6, 24.6, 10, 4)
    drum = resize(tower, 0.795)
    prism(m, drum, 24.6, 27.15, 16, 1, 16)
    r = drum
    for ratio, lo, hi in [(0.84, 27.15, 28.5), (0.52, 28.5, 29.48), (0.16, 29.48, 30)]:
        t = resize(drum, ratio)
        taper(m, r, t, lo, hi, 16)
        r = t
    m.cap(shape_rings(r), 30, 16)
    m.block(1, -14.4, 33, 8.8, 4.65, 5.24, 17, 25)
    m.block(1, -15, 32.5, 2.5, -1.35, 4.65, 9, 19)
    for j in range(10):
        m.block(-15.2 + 3.60 * j, -18.25, 0.77, 0.91, -1.45, 4.66, 16, 16)
    if m.lod == 0:
        for j in range(9):
            lancet(m, -13.4 + 3.60 * j, -18.75, 0, 2.86, 4.65, 16, 19)
        for a, b, at, length in edges(tower):
            m.rib(at(0.01), at(0.15), 0.52, 5.25, 25.3, 16, 16)
            if a[1] < -9.5:
                for h in (10.1, 14.8, 19.45):
                    m.rib(a, b, 0.14, h, 0.48 + h, 17, 16)
                m.rib(at(0.25), at(0.72), 0.15, 24.6, 25.08, 16, 16)
            dx, dy = a[0] - 1, a[1] + 11.3
            beam(m, (*a, 24.45), (1 + 0.79 * dx, -11.3 + 0.79 * dy, 27.85), 0.41, 17)
            beam(
                m,
                (1 + 0.79 * dx, -11.3 + 0.79 * dy, 27.85),
                (1 + 0.34 * dx, -11.3 + 0.34 * dy, 29.86),
                0.29,
                17,
            )
        for a, b, at, length in edges(p):
            if length > 10:
                n = max(2, round(length / 4.45))
                for j in range(1, n):
                    t = j / n
                    m.rib(at(t - 0.21 / length), at(t + 0.21 / length), 0.25, 0, 14.6, 16, 16)
                m.rib(a, b, 0.28, 1.0, 1.4, 17, 17)
                if (b[0] - a[0]) > 8:
                    panel(m, a, b, 13.58, 13.80, 0.26, 33)
        for j in range(4):
            m.block(1, -19 - j * 0.37, 30 - j * 0.3, 0.45, -1.4, 0.55 - 0.15 * j, 17, 17)
        for x in (-5, 5):
            m.block(x, 26, 6.05, 15, 14.46, 15.3, 18, 24)
            for y in (20, 24, 28, 32):
                m.block(x, y, 6.19, 0.3, 15.3, 15.55, 25, 25)
        m.block(1, -18.66, 33.4, 0.24, 5.04, 5.32, 16, 16)
        m.block(1, -18.8, 31.8, 0.11, 4.97, 5.05, 33, 33)


def guest_floors(m, p, lo, hi, n, spacing, sign=False):
    """Curtain wall with individually occupied rooms and a clear sign area."""
    rng = random.Random(m.window * 53 + round(lo * 17))
    lights = list(tenants(5, MATERIALS[5][3]))
    pool = [j for j, c in enumerate(lights) if max(c) > 69]
    quiet = [j for j, c in enumerate(lights) if max(c) < 16]
    x, y, _ = tile(5)
    for a, b, at, L in edges(p):
        if L < 3.45:
            m.wall(a, b, lo, hi, 30)
            continue
        bays = round(L / spacing)
        for j in range(n):
            occupied = rng.uniform(0.15, 0.62)
            mode = False
            for i in range(bays):
                if i % 2 == 0 or rng.random() < 0.35:
                    mode = rng.random() < occupied
                clear = (j >= n - 2) and (
                    (
                        sign == "bund"
                        and ((b[0] > a[0] and i >= bays * 0.36) or (b[0] < a[0] and i < bays * 0.64))
                    )
                    or (sign == "ascott" and b[0] > a[0] and i < bays * 0.58)
                )
                slot = rng.choice(pool if mode and not clear else quiet)
                u = x + (slot % 16) * PITCH
                v = y + (slot // 16) * PITCH
                uv = ((u + 3.3) / SIZE, (v + 2.6) / SIZE, (u + 26.8) / SIZE, (v + 24.25) / SIZE)
                m.panel(
                    at(i / bays),
                    at((i + 1) / bays),
                    lo + j * (hi - lo) / n,
                    lo + (j + 1) * (hi - lo) / n,
                    uv,
                )
    m.cap(shape_rings(p), hi, 14)


def home(m, o):
    p = outline(o)
    w, d, h = o["dims"]
    kind = o["focus"]
    f = o["floors"]
    sunac = kind == "sunac"
    if m.lod == 2:
        prism(m, reduced(p, 2.6, 16), -1.4, h, 8 if sunac else 5, f)
        return
    if sunac:
        # Keep the mapped recess between the two short north returns.
        prism(m, p, -1.4, 5.1, 9, 1)
        if m.lod:
            prism(m, p, 5.1, h - 2, 5, f - 1)
        else:
            guest_floors(m, p, 5.1, h - 2, f - 1, 4.1)
        ledge(m, p, h - 2.25, 0.81, 16, 0.42)
        fins(m, p, 5.1, h - 1.9, 4.1, 0.73, 0.28, 16, solid=not m.lod)
        m.block(0, -1.7, w * 0.70, d * 0.53, h - 1.44, h + 1.0, 19, 22)
        if not m.lod:
            for x in (-w * 0.48, w * 0.48):
                m.block(x, 0, 1.49, d + 0.50, 0, h - 1.48, 16, 16)
            for j, z in enumerate(np.linspace(5.15, h - 2.46, f)):
                strip(m, p, z, 0.48 if j % 3 == 1 else 0.17, 16 if j % 3 == 1 else 22, 0.22)
            for off in (-1, 1):
                x = off * w * 0.24
                m.block(x, -d * 0.5 - 0.17, 0.66, 0.72, 5.12, h - 2.42, 16, 22)
                for t in (-0.041, 0.041):
                    m.block(x + w * t, -d * 0.5 - 0.17, 0.23, 0.74, 5.12, h - 2.42, 19, 22)
                m.block(off * w * 0.35, -1.21, w * 0.14, 7.98, h - 1.4, h + 0.65, 18, 25)
                m.block(off * w * 0.20, -2.21, w * 0.19, 5.78, h + 1, h + 1.36, 22, 26)
            m.block(0, -d / 2 - 1, w * 0.54, 2.23, 4.04, 4.52, 22, 22)
    else:
        # Pale towers with a masonry plinth. Long recessed bays alternate with
        # projecting stacks of enclosed balconies and white horizontal sills.
        plinth = 6.6 if f == 12 else 9.65
        prism(m, p, -1.4, plinth, 4, 2 if f == 12 else 3)
        prism(m, p, plinth, h - 1.38, 5, f - 3)
        ledge(m, p, h - 1.38, 1.25, 16, 0.35)
        strip(m, p, plinth - 0.31, 0.42, 17, 0.42)
        if f > 15:
            strip(m, p, h * 0.32, 0.64, 21, 0.22)
            strip(m, p, h * 0.74, 0.58, 17, 0.23)
        for t in (-0.28, 0.28):
            m.block(t * w, 0, w * 0.21, d * 0.36, h - 0.08, h + 2.66, 16, 22)
        if m.lod == 0:
            for a, b, at, L in edges(p):
                if L < 14:
                    continue
                if abs(a[0] - b[0]) < L * 0.66:
                    # North Bund towers have large pale end walls with three
                    # narrow rows of windows and a grey-beige middle band.
                    panel(m, a, b, 0, plinth, 0.18, 42)
                    panel(m, a, b, plinth, h - 1.38, 0.19, 16)
                    panel(m, a, b, h * 0.29, h * 0.56, 0.27, 43)
                    dx, dy = (b[0] - a[0]) / L, (b[1] - a[1]) / L

                    def end_face(t):
                        x, y = at(t)
                        return x + dy * 0.32, y - dx * 0.32

                    for start in [0.31, 0.47, 0.60]:
                        m.wall(
                            end_face(start), end_face(start + max(0.087, 1.48 / L)), 0.39, h - 1.47, 6, f
                        )
                    panel(m, a, b, h * 0.74, h * 0.74 + 0.42, 0.34, 17)
                    continue
                n = max(2, round(L / 12.8))
                for j in range(n):
                    p0, p1 = at((j + 0.14) / n), at((j + 0.54) / n)
                    m.rib(p0, p1, 0.87, plinth, h - 1.3, 16, 16)
                    x, y = p0
                    xx, yy = p1
                    dx, dy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
                    m.wall(
                        (x + dy * 0.9, y - dx * 0.9),
                        (xx + dy * 0.9, yy - dx * 0.9),
                        plinth,
                        h - 1.33,
                        5,
                        f - 3,
                    )
                    for k in range(1, f - 3):
                        z = plinth + (h - plinth - 1.33) * k / (f - 3)
                        panel(m, p0, p1, z - 0.22, z + 0.28, 0.98, 16)
                        if k % 2 == 0 or ((k + j) % 5 != 0):
                            x, y = at((j + 0.67) / n)
                            m.block(x + 0.35 * dy, y - 0.35 * dx, 1.08, 0.57, z + 0.16, z + 0.77, 25, 22)
                if L > 27:
                    m.rib(at(0.40), at(0.60), 1.6, 3.36, 3.82, 19, 25)
            for t in (-0.28, 0.28):
                m.block(t * w, 1, w * 0.16, d * 0.32, h + 2.66, h + 3.16, 18, 25)
                m.block(t * w, -0.1, w * 0.06, d * 0.25, h + 3.16, h + 3.76, 19, 22)
    if not m.lod:
        strip(m, p, h - 1.4, 0.14, 33 if sunac else 28, 0.51)


def ascott(m, o):
    w, d, h = o["dims"]
    n = o["floors"]
    tall = o["focus"] == "ascott"
    if m.lod == 2:
        p = rounded(w, d, 1.45, 1)
        prism(m, p, -1.35, h, 5, n)
        strip(m, p, h - 0.49, 0.31, 33)
        return
    # Four-storey crown with a continuous recessed gallery below it.
    p = rounded(w, d, 1.53, 4 if m.lod == 0 else 2)
    pitch = (h - 5.2) / (n - 1)
    cut = h - 4 * pitch
    foot = rounded(w - 0.6, d - 0.8, 1.46, 2)
    prism(m, foot, -1.45, 5.2, 8, 1)
    if m.lod:
        prism(m, p, 5.2, cut - 1.32, 5, n - 5)
    else:
        guest_floors(m, p, 5.2, cut - 1.32, n - 5, 4.54 if tall else 3.93)
    prism(m, resize(p, 0.954, 0.913), cut - 1.32, cut, 30)
    guest_floors(m, p, cut, h, 4, 4.54 if tall else 3.93, "bund" if tall else "ascott")
    for lo, hi in [(5.2, cut - 1.32), (cut, h)]:
        fins(m, p, lo, hi, 4.54 if tall else 3.93, 1.84 if tall else 1.38, 0.22, 16, solid=not m.lod)
    for i in range(n):
        z = 5.2 + i * pitch - 0.23
        if m.lod and i % 4 != 0:
            continue
        strip(m, p, z, 0.21, 19, 0.36)
        if i == 0 or (not m.lod and i % 3 == 0 and i < n - 5):
            strip(m, p, z - 0.095, 0.11, 33, 0.34)
    ledge(m, p, h - 0.13, 0.42, 18, 0.30)
    m.block(0, 0.75, w * 0.61, d * 0.47, h + 0.29, h + 1.63, 22, 26)
    if not m.lod:
        for i in (-1, 0, 1):
            m.block(w * i * 0.182, 0.65, w * 0.158, d * 0.34, h + 1.63, h + 2.17, 18, 25)
        for a, b, at, L in edges(p):
            if L < 6:
                continue
            bays = round(L / (4.54 if tall else 3.93))
            width = (0.81 if tall else 0.65) / L
            for j in range(1, bays):
                t = j / bays
                if tall and (b[0] > a[0] and j >= bays * 0.44 or b[0] < a[0] and j <= bays * 0.55):
                    continue
                if not tall and b[0] > a[0] and j < bays * 0.57:
                    continue
                panel(m, at(t - width), at(t + width), h - pitch, h - 0.44, 0.27, 40)
        # Identification panels stand off the top two floors on both long faces.
        for sign in (-1, 1):
            y = -sign * d / 2
            for x in np.linspace(-w * 0.417, w * 0.417, 9):
                m.block(x, y, 0.18, 0.69, 5.1, h - 0.42, 19, 22)
            m.block(0, y - sign * 0.91, w * 0.75, 2.44, 4.69, 5.1, 19, 22)
            m.block(0, y - sign * 2.16, w * 0.72, 0.13, 4.78, 4.98, 33, 33)
    if tall:
        north_bund(m, d, h)
        letters(m, "ASCOTT", (5.9, d * 0.5), (-5.9, d * 0.5), 5.43, 1.49, 0.53)
    else:
        letters(m, "ASCOTT", (-16, -d * 0.5), (-2, -d * 0.5), h - 5.13, 2.15, 0.59, 41)
        letters(m, "ADOOR", (5.9, d * 0.5), (-5.9, d * 0.5), 5.49, 1.47, 0.56, 33)


def oval(m, o):
    w, d, h = o["dims"]
    # A soft triangular plan, fuller at the main lobby.
    n = [26, 14, 8][m.lod]
    p = ring(w, d, n)
    p = s.transform(p, lambda v: v * [1, 1] + np.stack([v[:, 0] * 0, 0.13 * v[:, 1] * v[:, 0] / w], axis=1))
    if m.lod == 2:
        prism(m, p, -1.15, h, 9, 4)
        return
    prism(m, resize(p, 0.95), -1.2, 4.8, 9)
    prism(m, p, 4.8, h - 1.15, 8, 3)
    strip(m, p, 4.87, 0.28, 33)
    prism(m, p, h - 1.15, h, 22)
    prism(m, resize(p, 0.74), h, h + 1.54, 19, roof=26)
    if m.lod == 0:
        for i, (a, b, at, L) in enumerate(edges(p)):
            if i % 4 != 2:
                m.rib(at(0.06), at(0.86), 0.27, 4.8, h - 1.15, 16 if i % 3 else 17, 17)
            panel(m, at(0.01), at(0.08), 5.05, h - 1.18, 0.34, 33)
            panel(m, at(0.09), at(0.85), h - 1.19, h - 0.07, 0.39, 40)
        strip(m, p, h - 1.34, 0.22, 33, 0.36)
        strip(m, p, h - 6, 0.30, 19, 0.37)
        m.block(2, 0, 10, 6.8, h + 1.54, h + 2.61, 22, 25)


def annex(m, o):
    p = outline(o).buffer(-0.53, join_style="mitre")
    prism(m, p, -1.2, 15.6, 10, 4)
    if m.lod == 2:
        return
    ledge(m, p, 15.4, 0.61, 16)
    strip(m, p, 3.87, 0.43, 17)
    rooftop(m, p, 16.1, 13, 6, mat=17)
    if not m.lod:
        fins(m, p, 0, 15.47, 5.67, 0.51, 0.28, 17)
        for z in (1.0, 7.94, 11.74):
            strip(m, p, z, 0.22, 16, 0.24)
        for x in (-16, 0, 16):
            m.block(x, -9.1, 6.2, 1.27, 3.55, 3.84, 17, 16)


def club(m, o):
    p = outline(o)
    prism(m, p, -1.3, 9, 9, 2, (25 if o["source_id"] == 2678788888 else 37) if m.lod == 0 else 14)
    if m.lod == 2:
        return
    ledge(m, p, 8.58, 0.70, 19)
    ledge(m, p, 4.35, 0.42, 17, 0.61)
    rooftop(m, p, 9.06, 13, 6)
    if not m.lod:
        fins(m, p, 0, 8.85, 4.43, 0.65, 0.44, 16)
        strip(m, p, 4.43, 0.14, 33, 0.71)
        strip(m, p, 8.4, 0.17, 33, 0.52)
        for a, b, at, L in edges(p):
            if L > 24:
                m.rib(at(0.17), at(0.43), 1.6, 4.1, 4.49, 18, 22)


def aia(m, o):
    # The glazed central wall is recessed between much brighter vertical
    # corner frames. The broader shadow gap at the top carries the sign.
    p = outline(o)
    if m.lod == 2:
        prism(m, p, -1.55, 179.9, 8, 37)
        return
    skirt = polygon(
        [(-39, -24), (-26, -30), (25, -30), (36, -17), (36, 23), (31, 26), (-32, 31), (-39, 26)]
    )
    prism(m, skirt, -1.55, 11.16, 9, 2, 14)
    strip(m, skirt, 10.69, 0.53, 22, 0.26)
    prism(m, p, 11.15, 164.5, 8, 34)
    prism(m, p, 164.5, 179.94, 30, 1, 26)
    for a, b, at, L in edges(p):
        if L < 10:
            continue
        for t in (0, 0.93):
            m.rib(at(t), at(t + 0.07), 0.76, 11, 180.04, 22, 25)
            panel(m, at(t + 0.022), at(t + 0.03), 11.1, 179.9, 0.86, 34)
        # Alternating metal blades and thin, blue-white facade lights.
        n = round(L / (1.90 if not m.lod else 4.2))
        for j in range(1, n):
            t = j / n
            if 0.07 < t < 0.93:
                u, v = at(t - 0.14 / L), at(t + 0.14 / L)
                if not m.lod:
                    m.rib(u, v, 0.58, 11.1, 179.91, 22, 25)
                    if j % 3 == 0:
                        panel(m, u, at(t - 0.026 / L), 155 + (j * 23) % 10, 179.87, 0.64, 34)
                else:
                    panel(m, u, v, 11.1, 179.93, 0.65, 22)
        if b[0] > a[0] + 12 or b[1] > a[1] + 12:
            panel(m, at(0.438), at(0.91), 166.25, 178.72, 0.90, 19)
            letters(m, "AIA", at(0.457), at(0.906), 168.38, 8.25, 1.22, 32, 0.29)
        if not m.lod:
            for z in np.linspace(15.1, 164.25, 33):
                panel(m, a, b, z - 0.09, z + 0.19, 0.16, 22)
            for z in (55.72, 110.6, 163.83):
                panel(m, a, b, z - 0.63, z + 0.54, 0.23, 30)
    for z in (12.31, 164.3, 179.6):
        strip(m, p, z, 0.33, 22, 0.98)
    m.block(0, 0, 27, 25, 179.94, 180.43, 26, 18)
    if m.lod == 0:
        for x in (-10, -4, 4, 10):
            for y in (-7, 0, 7):
                m.block(x, y, 4.4, 5.1, 180.43, 181.05, 22, 26)
        fins(m, skirt, 0.3, 10.9, 6.6, 0.42, 0.31, 19)
        strip(m, skirt, 5.35, 0.30, 33, 0.36)
        for a, b, at, L in edges(skirt):
            if L > 36:
                m.rib(at(0.30), at(0.72), 2.45, 6.2, 6.75, 19, 22)
                panel(m, at(0.30), at(0.72), 6.14, 6.23, 2.46, 33)


def theatre(m, o):
    # The warm foyer and cool wire horizontal bands distinguish the theatre
    # from the tower even at night.
    p = outline(o)
    if m.lod == 2:
        prism(m, p, -1.2, 28.1, 9, 4)
        m.block(5.2, 1.25, 46, 28, 28, 32, 19, 26)
        return
    foot = resize(p, 0.958, 0.923)
    prism(m, foot, -1.2, 10.6, 9, 2)
    prism(m, p, 10.6, 28, 30)
    stage = polygon(rect(48, 31, 6, 1.15))
    prism(m, stage, 28, 32.55, 19, roof=26)
    fins(m, foot, 0, 10.62, 5, 0.46, 0.26, 22, solid=not m.lod)
    for a, b, at, L in edges(p):
        if L < 7:
            continue
        n = max(3, round(L / 3))
        for j in range(n):
            if not m.lod:
                m.rib(at((j + 0.04) / n), at((j + 0.17) / n), 0.27, 10.6, 28.14, 22, 19)
                panel(m, at((j + 0.27) / n), at((j + 0.94) / n), 11.23, 27.4, 0.06, 24)
        for j in range(0, 15, 1 if not m.lod else 3):
            z = 10.78 + 1.19 * j
            panel(m, a, b, z, z + 0.20, 0.34, 34)
            if not m.lod:
                panel(m, a, b, z + 0.32, z + 0.5, 0.22, 22)
    strip(m, p, 27.95, 0.31, 34, 0.36)
    strip(m, p, 10.22, 0.56, 19, 0.25)
    for a, b, at, L in edges(foot):
        if L < 21:
            continue
        n = round(L / 5.0)
        for j in range(n):
            panel(m, at((j + 0.16) / n), at((j + 0.81) / n), 5.4, 9.71, 0.15, 33 if j % 4 != 2 else 21)
            if not m.lod:
                for k in (0.27, 0.45, 0.65):
                    panel(m, at((j + k) / n), at((j + k + 0.047) / n), 5.4, 9.71, 0.20, 19)
        m.rib(at(0.22), at(0.68), 3.1, 4.29, 4.87, 21, 18)
        panel(m, at(0.22), at(0.68), 4.29, 4.48, 3.15, 33)
    if not m.lod:
        strip(m, stage, 32.48, 0.16, 34)
        for a in (-1, 1):
            for j in (-1, 0, 1):
                m.block(6 + 12 * j, a * 9, 9, 5.23, 32.55, 33.25, 22, 25)


def raffles(m, o):
    # Each individual tower axis follows the mapped slab, not the podium.
    p = outline(o)
    towers = ((-70, 1, -43.1, 74, 33), (67.8, -33, -45, 71, 37))
    # Carry the full footprint of each shaft through to the glazed lobby.
    # The OSM podium cuts diagonally into the base of the eastern tower.
    for x, y, ang, w, d in towers:
        p = p.union(shift(polygon(rect(w, d)), x, y, ang))
    if m.lod == 2:
        prism(m, reduced(p, 9.5, 9), -1.5, 26.7, 9, 5)
        for x, y, ang, w, d in towers:
            prism(m, shift(polygon(rect(w, d)), x, y, ang), 26.7, 263, 8, 50)
        return
    p = reduced(p, 1.75 if not m.lod else 4, 35 if not m.lod else 20)
    # A cut in the south arcade opens on to the stepped shopping plaza.
    atrium = ring(56, 42, 16 if not m.lod else 9, -13, -36)
    lot = s.difference(p, atrium)
    prism(m, lot, -1.47, 9, 9, 2)
    prism(m, lot, 9, 26.7, 9, 3, 25)
    strip(m, p, 26.4, 0.61, 16, 0.59)
    strip(m, p, 8.65, 0.51, 17, 0.48)
    for k in range(3):
        drum = resize(atrium, 1.0 - k * 0.12)
        well = resize(atrium, 1.0 - (k + 1) * 0.12)
        step = drum.difference(well) if k < 2 else drum
        prism(m, step, -1.6, 3.45 - k * 1.4, 17, 1, 16)
        if k < 2:
            strip(m, well, 3.14 - k * 1.4, 0.13, 33, -0.18)
    gardens = lot.buffer(-3.8, quad_segs=2)
    for x, y, ang, w, d in towers:
        a, b = w / 2, d / 2
        slab = polygon(
            [
                (-a, -b),
                (a, -b),
                (a, b),
                (0.5 * a, b),
                (0.5 * a, b - 5.25),
                (-0.5 * a, b - 5.25),
                (-0.5 * a, b),
                (-a, b),
            ]
        )
        body = shift(slab, x, y, ang)
        gardens = gardens.difference(body.buffer(3.5, quad_segs=2))
        prism(m, body, 26.7, 250.3, 8, 45)
        prism(m, body, 250.3, 263, 30, 1, 26)
        for j in range(46):
            z = 26.7 + j * (250.3 - 26.7) / 45
            if not m.lod or j % 4 == 0:
                strip(m, body, z, 0.72 if j % 11 else 1.42, 16, 0.29)
        for a, b, at, L in edges(body):
            for t in (0, 1 - 0.85 / L):
                panel(m, at(t), at(t + 0.85 / L), 26.7, 263, 0.42, 16)
            if L < 7:
                continue
            n = round(L / (1.25 if not m.lod else 3.32))
            for j in range(n):
                material = 40 if j % 3 != 2 else 21
                panel(m, at((j + 0.06) / n), at((j + 0.39) / n), 250.85, 262.68, 0.28, material)
                if not m.lod:
                    panel(m, at((j + 0.87) / n), at((j + 0.98) / n), 26.77, 262.96, 0.37, 22)
            for z in (80.8, 136.09, 190.6, 250.8, 262.65):
                panel(m, a, b, z, z + 0.21, 0.5, 33)
        if not m.lod:
            lid = shift(polygon(rect(w * 0.67, d * 0.53, 0, -2.25)), x, y, ang)
            prism(m, lid, 263, 263.25, 22, roof=18)
            for i in range(6):
                fan = shift(polygon(rect(5.47, 9, (i - 2.5) * 7, -2)), x, y, ang)
                prism(m, fan, 263.25, 263.76, 22, roof=26)
    if not m.lod:
        fins(m, p, 0, 26.75, 5.37, 0.69, 0.62, 17)
        for z in (5.4, 15.32, 21.44, 26.14):
            strip(m, p, z, 0.17, 33, 0.77)
        strip(m, p, 26.7, 1.13, 16, 0.07, solid=True)
        # Paved approaches to the three oval skylights, with planted strips
        # and a narrow perimeter walkway on the podium.
        for x, y, ang, w, d in [(-49, 53, -0.14, 47, 19), (29, 52, 0.42, 43, 23), (-4, 12, 0.96, 27, 14)]:
            eye = shift(ring(w, d, 16), x, y, math.degrees(ang))
            gardens = gardens.difference(eye.buffer(3.9, quad_segs=2))
            prism(m, resize(eye, 1.14, 1.24), 26.7, 27.07, 17, roof=16)
            prism(m, eye, 26.7, 28.85, 22, roof=24)
            top = resize(eye, 0.73)
            taper(m, eye, top, 28.85, 31.21, 23)
            m.cap(shape_rings(top), 31.21, 24)
            strip(m, top, 31.03, 0.54, 16, 0.01, solid=True)
            for u, v, at, L in edges(eye):
                a, b = u
                beam(m, (a, b, 28.9), (x + (a - x) * 0.73, y + (b - y) * 0.73, 31.23), 0.29, 16)
                beam(m, (x + (a - x) * 0.73, y + (b - y) * 0.73, 31.25), (x, y, 31.25), 0.23, 25)
            strip(m, eye, 28.5, 0.22, 33)
        for path in [
            [(-113, 25), (-38, 48), (-15, 43), (-4, 31), (31, 32), (94, 46)],
            [(-75, 88), (-41, 67), (-20, 40), (12, 6), (28, -32), (41, -60)],
            [(4, 87), (13, 48), (42, 17), (60, 16), (94, 46)],
            [(-33, -72), (-51, -45), (-33, 13), (-11, 40)],
        ]:
            gardens = gardens.difference(s.LineString(path).buffer(1.77, quad_segs=2))
        for g in s.get_parts(gardens):
            if g.area < 26:
                continue
            prism(m, g.simplify(0.61), 26.7, 27.23, 17, roof=37)


def jib(m, x, y, low, pivot, angle, rise, reach):
    """A luffing jib, lattice tower, counterweight, stays and dim red tip."""
    theta = math.radians(angle)
    co, si = math.cos(theta), math.sin(theta)

    def loc(t, h, offset=0):
        return (x + co * t - si * offset, y + si * t + co * offset, pivot + h)

    if m.lod == 0:
        for a in (-1.32, 1.32):
            for b in (-1.32, 1.32):
                m.block(x + a, y + b, 0.39, 0.39, low, pivot, 38, 38)
        n = round((pivot - low) / 4)
        for j in range(n):
            height = low + (pivot - low) * j / n
            m.block(x, y, 2.85, 2.85, height, height + 0.28, 38, 38)
            c = 1 if j % 2 else -1
            for a in (-1.32, 1.32):
                beam(
                    m,
                    (x - 1.32 * c, y + a, height),
                    (x + 1.32 * c, y + a, height + (pivot - low) / n),
                    0.27,
                    38,
                )
                beam(
                    m,
                    (x + a, y - 1.32 * c, height),
                    (x + a, y + 1.32 * c, height + (pivot - low) / n),
                    0.27,
                    38,
                )
    else:
        m.block(x, y, 2.33, 2.33, low, pivot, 38, 38)
    beam(m, loc(-10, 0), loc(3, 0), 2.52, 38)
    beam(m, loc(-9, -0.3), loc(-5, -0.3), 3.92, 18)
    beam(m, loc(-7, 1), loc(-4, 10), 0.98, 38)
    beam(m, loc(0, 0), loc(-4, 10), 0.98, 38)
    beam(m, loc(-4, 10), loc(reach, rise), 0.16, 18)
    if m.lod == 0:
        for side in (-0.87, 0.87):
            beam(m, loc(0, 0, side), loc(reach, rise, side), 0.51, 38)
            for i in range(14):
                t = (i + 0.5) / 14
                mid = loc(reach * t, rise * t + 2.45)
                for dt in (-0.5 / 14, 0.5 / 14):
                    beam(m, loc(reach * (t + dt), rise * (t + dt), side), mid, 0.23, 38)
        beam(m, loc(0, 2.45), loc(reach, rise + 2.45), 0.42, 38)
        beam(m, loc(reach, rise + 2.42), loc(reach, rise), 0.58, 38)
        beam(m, loc(reach, rise), loc(reach, -15), 0.11, 19)
        beam(m, loc(reach, -15), loc(reach, -17), 0.75, 38)
        beam(m, loc(2, 1.95), loc(4.5, 1.95), 2.34, 24)
    else:
        beam(m, loc(0, 0), loc(reach, rise + 1), 1.73, 38)
    for along, z in ((reach, rise + 2.54), (-10, 1.51)):
        a, b, h = loc(along, z)
        m.block(a, b, 0.92, 0.92, h - 0.48, h + 0.45, 35, 35)


def site91(m, o):
    # Treat 260 metres as an adjustable dated estimate for the exposed core.
    # The outer structure, installed skin, work deck and cranes trail/lead it.
    h = o["dims"][2]
    if m.lod == 2:
        m.block(0, 0, 74, 72, -1.55, h - 49, 36, 22)
        m.block(0, 0, 45, 46, h - 49, h, 17, 22)
        for x, sgn in ((-23, -1), (23, 1)):
            m.block(x, 0, 2.65, 2.65, h - 48, h + 15, 38, 38)
            beam(m, (x - sgn * 5, 0, h + 13), (x + sgn * 24, 0, h + 54), 1.69, 38)
        return
    from .mesh import clipcorners

    core = polygon(clipcorners(43.4, 43.4, 0.08))
    body = polygon(clipcorners(78, 76, 0.115))
    # A grey construction yard, incomplete concourse, service sheds and
    # perimeter barrier all stay within the parcel used by the local switch.
    m.block(0, 0, 127, 113, -1.5, 0.14, 18, 17)
    prism(m, body, 0.12, h - 124, 11, 26, 18)
    prism(m, core, h - 124, h, 17, 1, 22)
    outer = resize(body, 0.967)
    if m.lod == 0:
        strip(m, polygon(rect(126, 112)), 0, 2.65, 16, 0.25, True)
        for x in (-51, 50):
            for j in range(3):
                m.block(x, (j - 1) * 24, 9.2, 21.85, 0.12, 5.16, 11, 23, 2)
        for x in (-26, -2, 22):
            m.block(x, 46, 19, 7.31, 0.14, 6.7, 11, 16, 2)
        for a, b, at, L in edges(body):
            if L < 26:
                continue
            for t in (0.055, 0.33, 0.66, 0.945):
                m.rib(at(t - 0.016), at(t + 0.016), 0.56, 4, h - 124, 22, 22)
            for z in range(10, int(h - 125), 5):
                panel(m, a, b, z, z + 0.48, 0.33, 17)
        # Open steel floors: real gaps with the concrete core visible behind.
        for j in range(15):
            z = h - 124 + j * 5
            prism(m, outer, z, z + 0.75, 18, roof=22)
        for a, b, at, L in edges(outer):
            n = max(1, round(L / 9))
            for j in range(n):
                x, y = at(j / n)
                m.block(x, y, 1.66, 1.66, h - 124, h - 39, 17, 17)
                if L > 18 and j % 2 == 0:
                    beam(m, (*at(j / n), h - 124), (*at((j + 1) / n), h - 104), 1.18, 22)
                    beam(m, (*at(j / n), h - 84), (*at((j + 1) / n), h - 104), 1.18, 22)
        for a, b, at, L in edges(core):
            if L < 16:
                continue
            for i in range(10):
                for j in (0.17, 0.61):
                    panel(m, at(j), at(j + 0.18), h - 50 + 4.85 * i, h - 46.7 + 4.85 * i, 0.23, 19)
    else:
        prism(m, outer, h - 124, h - 66, 11, 11)
        strip(m, outer, h - 106, 1.8, 22)
        fins(m, outer, h - 124, h - 46, 11, 1.52, 0.34, 17, solid=False)
    for p, lo, hi in ((body, h - 68, h - 49), (resize(core, 1.135), h - 23, h + 0.15)):
        prism(m, p, lo, hi, 36, roof=18)
        strip(m, p, hi - 0.84, 0.94, 17, 0.35)
        strip(m, p, lo, 0.95, 22, 0.29)
        for z in np.arange(lo + 1.6, hi - 1.1, 4.83):
            strip(m, p, z, 0.35, 25, 0.28)
        if m.lod == 0:
            fins(m, p, lo, hi, 3.74, 0.27, 0.24, 18, solid=False)
            for a, b, at, L in edges(p):
                if L > 20:
                    panel(m, at(0.2), at(0.84), hi - 7.66, hi - 3.28, 0.42, 16)
                    panel(m, at(0.29), at(0.43), hi - 7.65, hi - 3.29, 0.45, 23)
                    panel(m, at(0.65), at(0.69), hi - 7.65, hi - 3.29, 0.46, 20)
            for x, y in list(p.exterior.coords)[::2][:-1]:
                m.block(x, y, 0.8, 0.8, hi, hi + 0.91, 35, 35)
    jib(m, -24.9, 8, h - 51, h + 16, 145, 44, 37)
    jib(m, 24.9, -7, h - 51, h + 11, -23, 34, 32)
    if m.lod == 0:
        for x in (-11, 0, 11):
            m.block(x, 1, 8.98, 24, h + 0.15, h + 0.28, 19, 19)
        for sign in (-1, 1):
            m.block(0, sign * 38.5, 5.4, 3.85, 0, h - 60, 18, 22)
            for z in np.arange(1, h - 61, 5.05):
                m.block(0, sign * 40.48, 5.22, 0.22, z, z + 0.45, 38, 38)
