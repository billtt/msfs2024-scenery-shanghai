"""Low polygon construction details shared by both airports and the North Bund."""

import math

import numpy as np
import shapely as s
from shapely.affinity import rotate, scale, translate

from .mesh import rect, shape_rings, uvbox
from .special import edges


def polygon(outer):
    return s.orient_polygons(s.Polygon(outer))


def outline(model):
    ring = model["rings"]
    return s.orient_polygons(s.Polygon(ring[0], ring[1:]))


def reduced(poly, tolerance, limit=24):
    poly = s.Polygon(poly.exterior).simplify(tolerance)
    while len(poly.exterior.coords) > limit + 1:
        tolerance *= 1.45
        poly = poly.simplify(tolerance)
    return s.orient_polygons(poly)


def rounded(w, d, rad, segments=3, x=0, y=0):
    """Rounded corners with real tangents and parallel central bays."""
    r = min(rad, w / 2 - 0.01, d / 2 - 0.01)
    p = s.Polygon(rect(w - r * 2, d - r * 2, x, y))
    return s.orient_polygons(s.buffer(p, r, quad_segs=segments))


def ring(w, d, n=12, x=0, y=0, a=0):
    return s.Polygon(
        [
            (x + w * 0.5 * math.cos(phi), y + d * 0.5 * math.sin(phi))
            for phi in (2 * math.pi * t / n + a for t in range(n))
        ]
    )


def shift(p, x=0, y=0, a=0):
    return translate(rotate(p, a, origin=(0, 0)), x, y)


def resize(p, kx, ky=None):
    return scale(p, kx, ky if ky else kx, origin="center")


def prism(m, p, lo, hi, face, levels=1, roof=14):
    if p.is_empty or hi <= lo:
        return
    for item in s.get_parts(p):
        if item.area < 0.15:
            continue
        if item.geom_type != "Polygon":
            continue
        rings = shape_rings(item)
        m.walls(rings, lo, hi, face, int(levels))
        if roof is not None:
            m.cap(rings, hi, roof)


def strip(m, p, z, width, mat, depth=0.16, solid=False):
    """Thin continuous band with a physical ledge when seen from above."""
    if solid:
        for start, end, _, _ in edges(p):
            m.rib(start, end, depth, z, z + width, mat, mat)
    else:
        for a, b, _, _ in edges(p):
            panel(m, a, b, z, z + width, depth, mat)


def panel(m, p, q, z0, z1, offset, mat):
    dx, dy = q[0] - p[0], q[1] - p[1]
    size = math.hypot(dx, dy)
    if size < 0.01:
        return
    ox, oy = dy / size * offset, -dx / size * offset
    m.wall((p[0] + ox, p[1] + oy), (q[0] + ox, q[1] + oy), z0, z1, mat)


def fins(m, poly, bottom, top, spacing, width, depth, colour, minimum=6, solid=True):
    for a, b, at, length in edges(poly):
        if length < minimum:
            continue
        n = max(1, round(length / spacing))
        t = min(width / (2 * length), 0.34 / n)
        for j in range(n + 1):
            u = j / n
            p, q = at(max(0, u - t)), at(min(1, u + t))
            if solid:
                m.rib(p, q, depth, bottom, top, colour, colour)
            else:
                panel(m, p, q, bottom, top, depth, colour)


def ledge(m, poly, bottom, height, mat=16, depth=0.45):
    prism(m, poly.buffer(depth, join_style="mitre", mitre_limit=2), bottom, bottom + height, mat, roof=mat)


def beam(m, start, end, width, mat):
    """An oriented four-sided beam, including for inclined crane jibs."""
    a, b = np.array(start, dtype=float), np.array(end, dtype=float)
    e = b - a
    if np.linalg.norm(e) < 0.005:
        return
    e /= np.linalg.norm(e)
    ref = [0, 0, 1] if abs(e[2]) < 0.95 else [1, 0, 0]
    u = np.cross(e, ref)
    u /= np.linalg.norm(u)
    v = np.cross(e, u)
    p0 = p1 = None
    uv0, uv1, u1, v1 = uvbox(mat)
    uv = [(uv0, v1), (u1, v1), (u1, uv1), (uv0, uv1)]
    corners = [(u * sx + v * sy) * width / 2 for sx, sy in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
    for p0, p1 in zip(corners, corners[1:] + corners[:1]):
        m.face([a + p0, a + p1, b + p1, b + p0], uv)
    m.face([a + k for k in reversed(corners)], uv)
    m.face([b + k for k in corners], uv)


def taper(m, base, top, z0, z1, mat):
    """Connect parallel horizontal sections with identical vertex order."""
    coords = list(base.exterior.coords)
    high = list(top.exterior.coords)
    assert len(coords) == len(high)
    u, v, r, b = uvbox(mat)
    for j in range(len(coords) - 1):
        m.face(
            [(*coords[j], z0), (*coords[j + 1], z0), (*high[j + 1], z1), (*high[j], z1)],
            [(u, b), (r, b), (r, v), (u, v)],
        )


def rooftop(m, poly, h, w, d, cols=2, mat=18):
    """Fit roof plant to the interior of an L/U-shaped slab."""
    if m.lod == 2:
        return
    from shapely.ops import polylabel

    center = polylabel(poly, tolerance=0.55)
    radius = center.distance(poly.boundary)
    a, b = min(w, radius * 1.36), min(d, radius * 0.95)
    if min(a, b) < 0.65:
        return
    x, y = center.coords[0]
    m.block(x, y, a, b, h, h + 2.34, mat, 25)
    if m.lod == 0:
        for j in range(cols):
            for sgn in (-1, 1):
                cx = x + a * ((j + 0.5) / cols - 0.5) * 0.90
                cy = y + sgn * b * 0.22
                m.block(cx, cy, a * 0.70 / cols, b * 0.33, h + 2.34, h + 2.94, 22, 26)
