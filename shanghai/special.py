"""Local mesh profiles for buildings whose silhouettes differ from their footprints.

All cuts are in metres in that site's rotated frame. Keep each facade in the
same atlas so that even a multi-tier roof still renders as a single primitive.
"""

import math

import numpy as np
import shapely as s

from .mesh import shape_rings


def edges(poly):
    points = shape_rings(poly)[0]
    for p, q in zip(points, points[1:] + points[:1]):
        length = math.dist(p, q)
        if length < 1:
            continue

        def at(t, p=p, q=q):
            return p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t

        yield p, q, at, length


def band(m, poly, start, thick, out, swatch=16):
    for p, q, _, length in edges(poly):
        if length > 1.25:
            m.rib(p, q, out, start, start + thick, swatch, swatch)


def corniced(m, poly, lo, hi, floors, face=10, cornice=16):
    rings = shape_rings(poly)
    m.walls(rings, lo, hi - 0.42, face, floors)
    m.walls(rings, hi - 0.42, hi, cornice, 1)
    m.cap(rings, hi)
    if m.lod == 0:
        band(m, poly, hi - 0.24, 0.34, 0.24, cornice)


def gascogne(m, p, h):
    """Huaihai Apartments, 1202 Huaihai Road. Symmetrical terraces and white ribs."""
    # Reported overall height includes the central stair crown.
    levels = [
        (p, 0, 10),
        (p.intersection(s.box(-17.4, -40, 17.4, 40)), 10, 12),
        (p.intersection(s.box(-9.3, -35, 9.3, 35)), 12, 13),
    ]
    pitch = (h - 2.6) / 13
    for shell, a, b in levels:
        if a == 0:
            m.walls(shape_rings(p), -1.4, 4.05, 9, 1)
            lo = 4.05
        else:
            lo = a * pitch
        corniced(m, shell, lo, b * pitch, b - max(1, a), 3)
        if m.lod == 0:
            for u, v, at, length in edges(shell):
                if v[0] - u[0] < 6 or u[1] > 0:
                    continue
                # Railings on either side of the three central vertical fins.
                for x1, x2 in ((-25, -4.4), (4.4, 25)):
                    t0 = max(0.015, (x1 - u[0]) / (v[0] - u[0]))
                    t1 = min(0.985, (x2 - u[0]) / (v[0] - u[0]))
                    if t0 >= t1:
                        continue
                    for k in range(max(1, a), b):
                        z = max(k * pitch, lo)
                        m.rib(at(t0), at(t1), 0.76, z, z + 0.64, 16, 17)
    m.block(0, -0.9, 12, 11.7, h - 2.6, h, 17, 25)
    if m.lod == 0:
        for dx in (-2.8, 0, 2.8):
            m.block(dx, -10.83, 0.77, 0.95, 3.9, h - 1.85, 16, 16)
        m.block(0, -11.1, 8.45, 3.72, 3.92, 4.39, 19, 25)
        m.block(0, -11.03, 5.7, 0.71, 0, 3.92, 29, 19)
        for x in (-6, 6):
            m.block(x, 1.66, 2.35, 4.3, h - 2.60, h - 0.97, 19, 22)


def yangtze(m, p, h):
    """Hankou Rd hotel. Successive setbacks from both street frontages."""
    # The mapped nine levels include the recessed roof level.
    street = [
        p,
        p.intersection(s.box(-42, -20.45, 27.35, 30)),
        p.intersection(s.box(-42, -16, 24, 30)),
        p.intersection(s.box(-35, -11, 19, 24)),
    ]
    # Step the wings towards the central axis and the rear court.
    pitch = h / 9.0
    lo = 0
    for poly, top in zip(street, [5, 7, 8, 9]):
        begin = lo * pitch
        if lo == 0:
            m.walls(shape_rings(p), -1.4, pitch, 9, 1)
            begin = pitch
        corniced(m, poly, begin, top * pitch, top - max(1, lo))
        if m.lod == 0:
            for u, v, at, length in edges(poly):
                if not ((u[1] < -6 and v[0] - u[0] > 7) or (u[0] > 14 and v[1] - u[1] > 7)):
                    continue
                bays = max(1, round(length / 5.5))
                for bay in range(bays):
                    if bay > 0:
                        m.rib(
                            at((bay - 0.035) / bays),
                            at((bay + 0.035) / bays),
                            0.26,
                            begin,
                            top * pitch + 0.19,
                            16,
                            16,
                        )
                    for k in range(max(2, lo), top):
                        u0, u1 = at((bay + 0.19) / bays), at((bay + 0.81) / bays)
                        z = k * pitch
                        m.rib(u0, u1, 0.98, z, z + 0.19, 16, 16)
                        m.rib(u0, u1, 0.91, z + 0.19, z + 0.74, 18, 22)
        lo = top
    if m.lod == 0:
        m.block(7.1, 8.8, 9.9, 9.6, h, h + 2, 17, 25)
        m.block(7.1, 8.8, 7.2, 7.1, h + 2, h + 3, 16, 19)
        m.block(12, -23.3, 10.6, 3.45, pitch, pitch + 0.53, 21, 25)


def cozy(m, p, h):
    """Six northern light wells interrupt the long block at 468–494 Huaihai Rd."""
    cuts = [s.box(x - 2.10, 1.3, x + 2.1, 5.95) for x in (-26, -15, -4, 7, 18, 27.6)]
    for well in cuts:
        if p.contains(well):
            p = p.difference(well)
    m.walls(shape_rings(p), -1.3, 3.5, 9, 1)
    corniced(m, p, 3.5, h - 3.2, 3)
    upper = p.intersection(s.box(-36, -8.1, 35, 8.4))
    corniced(m, upper, h - 3.2, h, 1, 3)
    if m.lod == 0:
        for z in (3.5, 7.2, 10.9):
            m.rib((-39.55, -9.07), (35.35, -9.08), 0.36, z, z + 0.37, 16, 16)
        for x in (-30.1, -19.7, -8.55, 2.7, 13.5, 23):
            m.block(x, 3.1, 2.83, 3.95, h, h + 1.07, 17, 19)
        for x in (-36.2, 32.07):
            m.block(x, -9.03, 1.38, 0.76, 0, h - 2.34, 21, 16)


def marine(m, p, h):
    """Twin bevelled ends, taller central glass core and a high glazed lobby."""
    rings = shape_rings(p)
    m.walls(rings, -1.45, 10.7, 8, 3)
    m.walls(rings, 10.7, 11.37, 16)
    corniced(m, p, 11.37, h - 8.7, 25, 9, 22)
    center = p.intersection(s.box(-18.95, -20, 18.95, 20))
    corniced(m, center, h - 8.7, h - 2.2, 2, 8, 16)
    m.block(0, 0.8, 25.6, 15.4, h - 2.2, h, 22, 25)
    if m.lod == 0:
        for u, v, at, length in edges(p):
            if length > 28:
                for f in (0.04, 0.18, 0.82, 0.96):
                    m.rib(at(f - 0.016), at(f + 0.016), 0.3, 10.7, h - 8.65, 16, 22)
                m.rib(at(0.31), at(0.69), 1.64, 9.87, 10.74, 19, 22)
            for z in np.arange(16, h - 10, 11.7):
                m.rib(u, v, 0.12, z, z + 0.49, 16, 16)
        for dx in (-7, 7):
            m.block(dx, 0, 7.1, 8.5, h, h + 0.84, 18, 24)


PROFILES = {"gascogne": gascogne, "yangtze": yangtze, "cozy": cozy, "marine": marine}
