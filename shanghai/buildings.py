"""Shared Shanghai typologies and site-specific shells with three LODs."""

import math

import numpy as np
import shapely as s

from .mesh import Mesh, clipcorners, rect, resize, shape_rings
from .special import PROFILES

FACADE = {
    "lane": (2, 2, 2, 10),
    "garden": (3, 3, 2, 10),
    "slab_red": (0, 1, 0, 3),
    "slab_gray": (1, 1, 0, 3),
    "slab_flat": (1, 0, 4, 3),
    "stepped": (4, 5, 1, 6),
    "tower": (5, 4, 6, 4),
    "point": (4, 5, 6, 5),
    "office": (8, 9, 8, 9),
    "campus": (7, 7, 0, 10),
    "podium": (9, 7, 8, 11),
    "manuf": (11, 11, 11, 7),
    "metal": (11, 11, 11, 7),
    "heritage": (10, 10, 2, 10),
    "shop": (7, 9, 3, 10),
}


def base(m, rings, top, mat, n, gable=None):
    """Ground skirts sink into terrain to accommodate local relief."""
    if m.lod == 0:
        m.walls(rings, -1.45, 0.37, 18)
        start = 0.37
    else:
        start = -1.05
    m.walls(rings, start, top, mat, n, gable)


def pitched(m, kind, w, d, h, n, mat):
    lane = kind == "lane"
    villa = kind == "garden"
    tile = 13 if kind == "slab_gray" or ((villa or lane) and m.seed % 5 in (1, 2)) else 12
    slope = min((0.19 if lane else 0.16) * d, 0.25 * h, 3.2)
    e = h - slope
    hip = 1 if villa or (not lane and m.seed % 3) else 0
    # A recessed wall line leaves room for enclosed balcony stacks on the south.
    inset = (0.063 * d if not villa else 0.04 * d) if m.lod == 0 else 0
    rings = [rect(w, d - inset, 0, inset / 2)]
    base(m, rings, e, mat, n, 10 if mat == 2 else 3)
    m.slope(w, d, e, h, tile, hip, 20 if tile == 12 else 18)
    if inset:
        m.cap([rect(w, inset, 0, -d * 0.5 + inset * 0.5)], e - 0.04, 17)
        bays = max(1, min(6, round(w / (8 if lane else 13))))
        for j in range(bays):
            x = w * ((j + 0.5) / bays - 0.5)
            span = w / bays
            if lane:
                # Party walls punctuate long ranks of shikumen. The front
                # gateway alternates with recessed plaster and brickwork.
                m.block(
                    x, -d / 2 + inset * 0.42, span * 0.39, inset * 1.10, 0, min(3.2, 0.69 * e), 10, 20, 1
                )
                if j:
                    m.block(x - span * 0.5, 0, 0.27, d * 0.22, h - slope * 0.26, h + 0.12, 18, 17)
            else:
                m.block(
                    x,
                    -d / 2 + inset * 0.54,
                    span * 0.48,
                    inset * 1.08,
                    0.22,
                    e - 0.24,
                    mat if villa else (1 if mat == 0 else 0),
                    18,
                    n,
                    17,
                )
                m.block(x, -d / 2 + inset * 0.54, span * 0.49, inset * 1.10, e - 0.24, e - 0.08, 16, 17)
            if w > 14:
                m.block(
                    x + 0.26 * span,
                    d * 0.09,
                    min(1.16, span * 0.13),
                    0.83,
                    h - slope * 0.52,
                    h + 0.58,
                    17,
                    19,
                )
        # Eaves and stair risers follow the block's actual length. The rear
        # of a walk-up gets a shared entrance stack for each access core.
        for side in (-1, 1):
            m.block(0, side * (d * 0.5 - 0.035), w + 0.16, 0.24, e - 0.16, e + 0.02, 18, 17)
        if lane or villa:
            if w > 10 and m.seed % 3 != 1:
                for i in range(min(3, bays)):
                    x = w * ((i + 0.5) / min(3, bays) - 0.5)
                    m.block(
                        x,
                        -d * 0.18,
                        min(2.2, w * 0.14),
                        d * 0.18,
                        e + slope * 0.36,
                        e + slope * 0.87,
                        10,
                        20,
                        1,
                        17,
                    )
            if villa and m.seed % 3 == 0:
                m.block(-w * 0.29, d * 0.18, w * 0.22, d * 0.28, e - 0.7, h + 0.15, 3, 18, 1)
                m.slope(w * 0.23, d * 0.29, h + 0.15, h + 0.91, tile, 1, 18, -w * 0.29, d * 0.18)
        if not (lane or villa):
            for j in range(bays):
                x = w * ((j + 0.5) / bays - 0.5)
                m.block(x, d * 0.476, min(3.12, w / bays * 0.46), d * 0.088, 0.18, e + 0.7, 10, 17, n, 17)
                m.block(x, d * 0.496, min(3.27, w / bays * 0.47), d * 0.13, 2.45, 2.71, 18, 17)
            # Sloped stair-head covers and occasional dark roof collectors.
            for j in range(min(3, bays)):
                x = w * ((j + 0.5) / min(3, bays) - 0.5)
                m.block(x, -d * 0.255, min(2.9, w * 0.13), d * 0.14, e + 0.14, e + slope * 0.76, 17, 24)
    elif m.lod == 1:
        m.block(w * 0.13, 0, w * 0.052, d * 0.10, h - 0.44, h + 0.61, 17, 18)


def courtyard_home(m, o):
    """Pudong farmhouses. Front yard, pitched main house and low projecting wing."""
    w, d, h = o["dims"]
    red = o["roof"]
    hip = 0.86 if m.seed % 4 == 1 else 0.46 if m.seed % 7 == 1 else 0
    n = o["floors"]
    sill = h - min(d * 0.187, 1.86, h * 0.22)
    main = 3 if m.seed % 3 else 0
    if m.lod == 2:
        m.walls([rect(w, d)], -1.06, sill, main, n, 16)
        m.slope(w, d, sill, h, red, hip, 25)
        return
    # Long plots represent a few attached households. A roof break and
    # porch on each home are visible above the fields on final approach.
    back = 0.104 * d
    front = back - 0.369 * d
    inset = 0.19
    units = max(1, round(w / 12.6))
    span = w / units
    trim = 20 if red == 12 else 18
    end = 16 if m.seed % 5 == 0 else 3
    m.walls([rect(w - 2 * inset, 0.738 * d, 0, back)], -1.22, sill, main, n, end)
    if units > 1 and m.seed % 4 in (1, 2):
        for i in range(units):
            x = (i + 0.5) * span - w / 2
            ridge = h - (0.47 if (i + m.seed) % 2 else 0)
            m.slope(span - 0.026, 0.782 * d, sill, ridge, red, hip, 25, x, back, ridge=trim)
    else:
        m.slope(w - 0.04, 0.782 * d, sill, h, red, hip, 25, 0, back, ridge=trim)
    gate = 1 if m.seed % 2 else -1
    for j in range(units):
        x = (j + 0.5) * span - w / 2
        wing = x + gate * span * 0.278
        porch = x - gate * span * 0.145
        length = 0.252 * d
        y = -0.5 * d + length * 0.5
        wing_floors = 2 if n == 3 and (m.seed + j) % 3 == 0 else 1
        top = min(sill - 0.5, 3.13 * wing_floors)
        m.block(wing, y, 0.315 * span, length, -1.14, top, main, 17, wing_floors, 25)
        if m.lod:
            continue
        # Low kitchen roof, yard entrance and slab above the porch.
        if (m.seed + j) % 3:
            m.slope(span * 0.347, length, top, top + 0.54, red, 0, 16, wing, y, ridge=trim)
        else:
            m.block(wing, y, span * 0.355, length, top, top + 0.21, 16, 25)
        wall_x = x - gate * span * 0.415
        m.block(wall_x, y, 0.21, length, -1.14, 1.05, 25, 16)
        m.block(porch, front - 0.04, 1.22, 0.21, 0.0, 2.37, 19, 25)
        m.block(porch, front - 0.44, 0.43 * span, 0.99, 2.53, 2.76, 25, 17)
        if n >= 2:
            height = sill / n
            m.block(porch, front - 0.39, 0.48 * span, 0.93, height - 0.08, height + 0.13, 16, 25)
            m.block(porch, front - 0.87, 0.46 * span, 0.11, height + 0.11, height + 0.84, 25, 16)
            for sign in (-1, 1):
                m.block(porch + sign * 0.222 * span, front - 0.73, 0.19, 0.23, -1, height + 0.77, 16, 25)
        if (j + m.seed) % 4 == 0:
            # Dormer and a short projecting clay tile eyebrow.
            px = x + span * 0.157
            m.block(px, back - d * 0.226, span * 0.218, d * 0.175, sill + 0.2, h - 0.38, 10, 17)
            m.slope(
                span * 0.249, d * 0.20, h - 0.38, h + 0.06, red, 0, 16, px, back - d * 0.226, ridge=trim
            )
    if m.lod == 0:
        for side in (-1, 1):
            m.block(
                0, back + side * 0.385 * d, w - 0.04, min(0.15, 0.021 * d), sill - 0.19, sill + 0.01, 16, 17
            )
        if m.seed % 3:
            m.block(w * 0.17, back + 0.057 * d, 1.08, 0.85, h - 0.39, h + 0.56, 17, 19)


def high_plan(kind, w, d, seed, lod):
    if lod == 2:
        return clipcorners(w, d, 0.18) if kind == "point" else rect(w, d)
    if kind == "point":
        if seed % 3 == 0:
            return clipcorners(w, d, 0.21)
        f = 0.22 if seed % 2 else 0.29
        ring = [
            (-f, -0.5),
            (f, -0.5),
            (f, -0.29),
            (0.5, -0.29),
            (0.5, 0.28),
            (0.27, 0.28),
            (0.27, 0.5),
            (-0.27, 0.5),
            (-0.27, 0.28),
            (-0.5, 0.28),
            (-0.5, -0.29),
            (-f, -0.29),
        ]
    elif kind == "tower":
        ring = [
            (-0.5, -0.4),
            (-0.35, -0.4),
            (-0.35, -0.5),
            (-0.11, -0.5),
            (-0.11, -0.37),
            (0.11, -0.37),
            (0.11, -0.5),
            (0.35, -0.5),
            (0.35, -0.4),
            (0.5, -0.4),
            (0.5, 0.32),
            (0.16, 0.32),
            (0.16, 0.5),
            (-0.16, 0.5),
            (-0.16, 0.32),
            (-0.5, 0.32),
        ]
    elif kind == "stepped":
        ring = [
            (-0.5, -0.47),
            (-0.15, -0.47),
            (-0.15, -0.36),
            (0.15, -0.36),
            (0.15, -0.47),
            (0.5, -0.47),
            (0.5, 0.33),
            (0.12, 0.33),
            (0.12, 0.5),
            (-0.12, 0.5),
            (-0.12, 0.33),
            (-0.5, 0.33),
        ]
    else:
        return rect(w, d)
    if kind == "tower" and seed % 3 == 1:
        # Recessed central stair and staggered side wings.
        ring = [
            (-0.5, -0.29),
            (-0.31, -0.29),
            (-0.31, -0.4),
            (-0.15, -0.4),
            (-0.15, -0.5),
            (0.15, -0.5),
            (0.15, -0.4),
            (0.31, -0.4),
            (0.31, -0.29),
            (0.5, -0.29),
            (0.5, 0.5),
            (0.27, 0.5),
            (0.27, 0.34),
            (-0.27, 0.34),
            (-0.27, 0.5),
            (-0.5, 0.5),
        ]
    if kind == "tower" and seed % 3 == 2:
        ring = [
            (-0.5, -0.18),
            (-0.28, -0.29),
            (-0.28, -0.37),
            (-0.10, -0.44),
            (0, -0.5),
            (0.10, -0.44),
            (0.28, -0.37),
            (0.28, -0.29),
            (0.5, -0.18),
            (0.5, 0.5),
            (0.25, 0.36),
            (0.08, 0.32),
            (0, 0.44),
            (-0.08, 0.32),
            (-0.25, 0.36),
            (-0.5, 0.5),
        ]
    if kind == "stepped" and seed % 3 == 2:
        ring = [
            (-0.5, -0.5),
            (-0.15, -0.5),
            (-0.15, -0.39),
            (0.2, -0.39),
            (0.2, -0.25),
            (0.5, -0.25),
            (0.5, 0.5),
            (0.2, 0.5),
            (0.2, 0.37),
            (-0.15, 0.37),
            (-0.15, 0.25),
            (-0.5, 0.25),
        ]
    return resize(ring, w, d)


def flats(m, kind, w, d, h, n, mat):
    tall = kind != "slab_flat"
    r = high_plan(kind, w, d, m.seed, m.lod)
    setback = min(4.1, h * 0.085) if tall and m.lod < 2 else 0
    e = h - setback
    base(m, [r], e, mat, n - int(bool(setback)), 3 if not tall else None)
    m.cap([r], e)
    if setback:
        # Recessed roof level, parapet band, lift rooms of different heights.
        inner = resize(r, 0.88, 0.83)
        m.walls([inner], e, h - 0.42, 6 if mat != 6 else 5, 1)
        m.walls([inner], h - 0.42, h, 16)
        m.cap([inner], h)
    if tall and m.seed % 4 == 1 and m.lod < 2:
        m.block(0, 0, w * 0.39, d * 0.52, h, h + 1.95, 17, 25)
        m.slope(w * 0.4, d * 0.53, h + 1.95, h + min(5, 0.13 * h), 13, 1, 18)
    else:
        m.boxroof(w, d, h, 1 if tall else 0)
    if m.lod != 0:
        return
    if not tall:
        rows = max(1, min(5, round(w / 15)))
        for j in range(rows):
            x = w * ((j + 0.5) / rows - 0.5)
            m.block(x, d * 0.48, min(w / rows * 0.23, 3.4), d * 0.046, 0, h + 0.56, 3, 17, n, 17)
            m.block(x, -d * 0.49, min(w / rows * 0.56, 8.5), d * 0.04, 0.24, h - 0.6, 4, 16, n, 17)
    else:
        # Thin pilasters only on the uninterrupted stretches of the perimeter.
        for j, p in enumerate(r):
            q = r[(j + 1) % len(r)]
            dx, dy = q[0] - p[0], q[1] - p[1]
            if math.hypot(dx, dy) < 6 or (abs(dx) > 0.01 and abs(dy) > 0.01):
                continue
            for f in (0.12, 0.88) if abs(dx) + abs(dy) > 11 else (0.15,):
                m.block(
                    p[0] + dx * f,
                    p[1] + dy * f,
                    0.42 if dx else 0.26,
                    0.26 if dx else 0.42,
                    0.14,
                    e + 0.48,
                    16 if m.seed % 2 else 21,
                    17,
                )
        if kind == "tower" and m.seed % 2:
            for v in (-1, 1):
                m.block(v * w * 0.21, d * 0.04, w * 0.105, d * 0.26, h, h + 1.75, 16, 22)
    # A dim entrance, visually distinct from the upper residential floors.
    x, y = r[0]
    xx, yy = r[1]
    if abs(yy - y) < 0.01:
        m.block((x + xx) / 2, y, min(3.8, (xx - x) * 0.65), 0.12, 0.18, 2.64, 29, 17)
        m.block((x + xx) / 2, y, min(4.3, (xx - x) * 0.70), 0.86, 2.64, 2.89, 17, 19)


def offices(m, w, d, h, n, mat):
    chamfer = (0.055, 0.105, 0.18, 0.038)[m.seed % 4]
    r = clipcorners(w, d, chamfer)
    if m.lod == 2 and chamfer < 0.13:
        r = rect(w, d)
    podium = min(h * 0.18, 9)
    top = h - min(h * 0.114, 7.1)
    if m.lod == 2:
        base(m, [r], h, mat, n)
        m.cap([r], h)
        return
    cur = resize(r, 0.91, 0.93)
    crown = resize(cur, 0.86, 0.84)
    base(m, [r], podium, 9 if mat == 8 else 8, max(1, round(podium / 4)))
    m.cap([r], podium)
    m.walls([cur], podium, top, mat, max(1, round(n * (top - podium) / h)))
    m.cap([cur], top)
    m.walls([crown], top, h - 0.42, 9, 1)
    m.walls([crown], h - 0.42, h, 28 if m.seed % 4 == 0 else 16)
    m.cap([crown], h)
    if m.lod == 0:
        m.boxroof(w * 0.7, d * 0.7, h, 2)
        for side in (-1, 1):
            for t in (-0.32, -0.16, 0, 0.16, 0.32):
                m.block(
                    t * w,
                    side * d * 0.465,
                    0.31,
                    0.49,
                    podium,
                    h - 0.44 if abs(t) < 0.17 else top + 0.55,
                    22,
                    25,
                )
            # Keep the continuous glazing visible behind the side fins.
            for y in (-0.22, 0.22):
                m.block(side * w * 0.455, y * d, 0.52, 0.52, podium, top + 0.65, 22, 17)
        # Office plant floor ribbons are deliberately sparse.
        if n >= 15:
            for z in [podium + 0.47, top - 0.77]:
                m.walls([resize(cur, 1.006, 1.006)], z, z + 0.55, 18)


def service(m, kind, w, d, h, n, mat):
    if kind in ("manuf", "metal"):
        peak = min(d * 0.08, 1.8, h * 0.15)
        e = h - peak
        count = min(5, max(1, round(d / 18))) if m.lod == 0 else 1
        base(m, [rect(w, d)], e, mat, n)
        for j in range(count):
            y = d * ((j + 0.5) / count - 0.5)
            m.slope(w, d / count, e, h, 23 if kind == "metal" else 14, 0, 22, 0, y)
            if m.lod < 2:
                m.block(0, y, w * 0.73, d / count * 0.078, h - 0.22, h + 0.3, 18, 30)
        return
    if kind == "campus":
        base(m, [rect(w, d)], h, mat, n, 3)
        m.cap([rect(w, d)], h)
        if m.lod == 0:
            for t in [-0.36, 0.36]:
                m.block(w * t, -0.48 * d, w * 0.1, 0.065 * d, 0.05, h + 1.14, 10, 17, n, 17)
            m.block(0, -0.496 * d, 0.22 * w, 0.044 * d, 0.05, h + 0.55, 9, 17, n, 17)
            m.block(0, -0.49 * d, 0.27 * w, 0.076 * d, 3.08, 3.6, 16, 25)
        elif m.lod == 1:
            m.boxroof(w, d, h)
        return
    if kind == "heritage":
        base(m, [rect(w, d)], h, 10, n)
        m.cap([rect(w, d)], h)
        m.boxroof(w, d, h)
        if m.lod == 0:
            for z in [h - 0.65, h * 0.19]:
                m.walls([rect(w + 0.1, d + 0.1)], z, z + 0.42, 16)
        return
    # Shopfronts and stepped retail podia.
    r = clipcorners(w, d, 0.08) if kind == "podium" and m.lod < 2 else rect(w, d)
    if m.lod < 2:
        level = min(h * 0.42, 4.1)
        base(m, [r], level, 9, 1)
        m.walls([r], level, level + 0.53, 28 if m.seed % 4 == 0 else 21)
        m.walls([r], level + 0.53, h, mat, max(1, n - 1))
    else:
        base(m, [r], h, mat, n)
    m.cap([r], h)
    m.boxroof(w, d, h, 2)
    if m.lod == 0 and kind == "podium":
        for t in (-1, 1):
            m.block(0, t * d * 0.32, w * 0.48, d * 0.114, h, h + 0.88, 18, 24)


def site(m, model, w, d, h, n, mat):
    """Extrude a site's real exterior and courtyards; distinguish eras and rooflines."""
    detail = model["detail"]
    family = model["family"]
    heritage = family == "heritage"
    office = family == "office"
    rings = model["rings"]
    p = s.Polygon(rings[0], rings[1:])
    if m.lod == 2:
        # Bound last-LOD vertex counts, including complex, jagged courtyards.
        p = s.Polygon(p.simplify(max(1.7, min(w, d) * 0.06)).exterior)
        tol = max(w, d) * 0.032
        for _ in range(9):
            simple = p.simplify(tol)
            if len(simple.exterior.coords) <= 18:
                break
            tol *= 1.45
        p = simple
    elif m.lod == 1:
        p = p.simplify(max(1.7, min(w, d) * 0.06))
    rings = shape_rings(p)
    if m.lod < 2 and detail in PROFILES:
        PROFILES[detail](m, p, h)
        return
    if detail in ("ruihua", "cornice", "riverside", "quay", "garden", "cozy", "yangtze", "gascogne"):
        mat = 10
    if detail in ("riverside", "quay"):
        mat = 2
    if detail in ("baodi", "marine"):
        mat = 8
    cap = min(1.8, h * 0.1) if heritage else min(1.4, h * 0.08)
    if m.lod == 2:
        base(m, rings, h, mat, n)
        m.cap(rings, h)
        return
    if m.lod == 1:
        base(m, rings, h - cap, mat, n)
    else:
        # Three-part base, middle and cornice. Ruihua has white bands at both ends.
        baseh = min(h * 0.32, 4.25 if office else 3.7)
        base(m, rings, baseh, 2 if detail == "garden" else 9 if office else 10 if heritage else 7, 1)
        m.walls(rings, baseh, baseh + cap * 0.49, 16 if heritage else 18)
        m.walls(rings, baseh + cap * 0.49, h - cap, mat, max(n - 1, 1))
    m.walls(rings, h - cap, h, 16 if heritage else 19)
    m.cap(rings, h)
    center = p.representative_point()
    clearance = min(center.distance(p.boundary) * 0.61, 6.6)
    cx, cy = center.x, center.y
    eh = min(h * 0.087, 4.55 if office else 2.6)
    if m.lod == 0:
        m.block(cx, cy, clearance * 2, clearance * 1.3, h, h + eh, 17 if heritage else 18, 25)
        if office or detail in ("quay", "riverside"):
            m.block(cx, cy, clearance * 1.37, clearance * 0.92, h + eh, h + eh * 1.48, 19, 22)
        if detail == "baodi":
            m.block(cx, cy, w * 0.60, d * 0.56, h, h + 3.3, 9, 14)
            for v in (-1, 1):
                m.block(cx + w * v * 0.20, cy, w * 0.11, d * 0.35, h + 3.3, h + 4.4, 22, 25)
        elif detail == "ruihua":
            # Fitted to the two arms of the L-shaped courtyard footprint.
            m.block(-19, -16, 7, 8, h, h + 3.1, 10, 25)
            m.block(17, -18, 5.2, 4.8, h, h + 2.3, 17, 26)
            for i in range(4):
                m.block(-9 + i * 5.7, -14.6, 2.6, 3.6, h, h + 0.67, 18, 24)
        elif detail == "riverside":
            for x in (-21, 20):
                m.block(x, -16, 10, 14, h, h + 2.15, 10, 25)
                m.block(x, -16, 7, 9, h + 2.15, h + 3.58, 17, 22)
        elif detail == "quay":
            # Both parts of the S-shaped Embankment House share brick and pale sills.
            for x in (-39, 37):
                m.block(x, -8.2, 9.8, 11.5, h, h + 2.16, 10, 25)
                m.block(x, -8.2, 7.3, 8.2, h + 2.16, h + 3.56, 17, 22)
        elif detail == "garden":
            for x in (-30, 31):
                m.block(x, 5, 6, 21, h, h + 0.86, 17, 25)
                m.slope(6, 21, h + 0.86, h + 2.4, 12, 1, 20, x, 5)
        for j, (x, y) in enumerate(rings[0]):
            a, b = rings[0][(j + 1) % len(rings[0])]
            length = math.hypot(a - x, b - y)
            if length < 4:
                continue
            dx, dy = (a - x) / length, (b - y) / length

            def segment(start, end, z0, z1, offset, swatch):
                u = x + dy * offset
                v = y - dx * offset
                m.wall((u + dx * start, v + dy * start), (u + dx * end, v + dy * end), z0, z1, swatch)

            def rib(start, end, z0, z1, offset, colour):
                m.rib(
                    (x + dx * start, y + dy * start),
                    (x + dx * end, y + dy * end),
                    offset,
                    z0,
                    z1,
                    colour,
                    colour,
                )

            if heritage:
                rib(0, length, h - 0.35, h + 0.29, 0.35, 16)
                if detail == "ruihua":
                    rib(0.05, length - 0.05, baseh - 0.35, baseh + 0.58, 0.38, 16)
                    if length > 10:
                        for start in np.arange(0.7, length - 4.2, 9.8):
                            rib(start, start + 3.6, baseh + 0.63, h - cap - 0.18, 0.41, 17)
                            for floor in range(1, n - 1):
                                z = baseh + 0.71 + (h - cap - baseh - 0.89) * (floor - 1) / (n - 1)
                                segment(start + 0.21, start + 3.39, z + 0.34, z + 2.58, 0.43, 10)
                    if length > 20:
                        rib(length * 0.41, length * 0.59, 3.07, 3.42, 1.22, 18)
                if detail == "quay" and length > 70 and dx > 0.95:
                    for i in range(8):
                        start = length * (i + 0.12) / 8
                        for level in range(2, n - 1):
                            z = level * h / n
                            rib(start, start + length * 0.083, z, z + 0.43, 0.86, 16)
                for z in (
                    [h - cap - 0.56, h * 0.33] if detail in ("riverside", "quay") else [h - cap - 0.56]
                ):
                    segment(0, length, z, z + 0.28, 0.11, 16)
                if detail in ("ruihua", "cornice", "garden"):
                    for f in np.arange(0.25, length - 0.4, 4.9):
                        rib(f, f + 0.32, baseh, h, 0.14, 16)
            elif office:
                if detail == "ribbon":
                    for level in range(2, n, 3):
                        segment(0, length, h * level / n, h * level / n + 0.45, 0.1, 16)
                else:
                    width = 2.85 if detail in ("baodi", "fins") else 6.3
                    for q in np.arange(0.33, length - 0.55, width):
                        rib(q, q + 0.28, baseh, h + 0.42, 0.31, 16)
                segment(0, length, h - 0.41, h - 0.16, 0.09, 29 if detail == "baodi" else 22)
                if detail == "baodi":
                    for pos in (0.03, 0.90):
                        rib(length * pos, length * (pos + 0.069), baseh, h + 0.29, 0.46, 22)
                    rib(0.05, length - 0.05, h * 0.5, h * 0.5 + 0.54, 0.41, 18)
                    rib(length * 0.31, length * 0.69, baseh, baseh + 0.54, 1.4, 19)


def generate(model, lod):
    m = Mesh(lod, model["seed"])
    m.window = model.get("window", m.seed)
    if "focus" in model:
        from .focus import draw

        draw(m, model)
        return m.finish()
    kind = model["family"]
    if kind == "village":
        courtyard_home(m, model)
        return m.finish()
    mat = FACADE[kind][m.seed % 4]
    params = (*model["dims"], model["floors"], mat)
    if "rings" in model:
        site(m, model, *params)
    elif kind in ("lane", "garden", "slab_red", "slab_gray"):
        pitched(m, kind, *params)
    elif kind in ("tower", "stepped", "point", "slab_flat"):
        flats(m, kind, *params)
    elif kind == "office":
        offices(m, *params)
    else:
        service(m, kind, *params)
    return m.finish()
