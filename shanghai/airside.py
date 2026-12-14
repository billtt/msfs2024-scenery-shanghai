"""Flight-side views of the city outside the two protected airport perimeters.

Dimensions use north/east coordinates and measured plans from the project
snapshot. Neighbourhood materials and rooftop layouts are interpretive.
"""

import math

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
from .mesh import rect, shape_rings, uvbox
from .signage import letters


def curve(nodes, n):
    """Chord-length Hermite interpolation through roof centre stations."""
    a = np.array(nodes, float)
    axis = np.r_[0, np.cumsum(np.linalg.norm(np.diff(a[:, :2], axis=0), axis=1))]
    tangents = np.gradient(a, axis, axis=0)
    stations = np.linspace(0, axis[-1], n)
    i = np.clip(np.searchsorted(axis, stations) - 1, 0, len(a) - 2)
    scale = (axis[i + 1] - axis[i])[:, None]
    t = (stations[:, None] - axis[i, None]) / scale
    return (
        (1 - 3 * t * t + 2 * t**3) * a[i]
        + (3 * t * t - 2 * t**3) * a[i + 1]
        + scale * (t * (1 - t) ** 2 * tangents[i] + (t - 1) * t * t * tangents[i + 1])
    )


def train(stations, ns):
    # Follow the actual four bending spines, sweeping the two rounded ends
    # outwards perpendicular to the facade.
    xy = stations[:, :2]
    tangent = np.gradient(xy, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    normal = tangent[:, ::-1] * [-1, 1]
    delta = normal * stations[:, 2, None]
    points = list(xy - delta)
    for j in range(1, ns):
        a = j * math.pi / ns
        points.append(xy[-1] + stations[-1, 2] * (math.sin(a) * tangent[-1] - math.cos(a) * normal[-1]))
    points.extend((xy + delta)[::-1])
    for j in range(1, ns):
        a = j * math.pi / ns
        points.append(xy[0] - stations[0, 2] * (math.sin(a) * tangent[0] - math.cos(a) * normal[0]))
    p = polygon(points)
    if not p.is_valid:
        raise ValueError("Ribbon self-intersection")
    return p


def underside(m, p, z, mat):
    # A bridge is visible from underneath, too.
    import mapbox_earcut as earcut

    r = shape_rings(p)[0][::-1]
    idx = earcut.triangulate_float64(np.array(r, float), np.array([len(r)], dtype="u4"))
    v = np.array(r)[idx.reshape(-1, 3)]
    if not len(v):
        return
    normal = np.array([0, 0, -1])
    idx = idx.reshape(-1, 3)[:, ::-1].ravel()
    m.face([(*pt, z) for pt in r], [uvbox(mat)[:2]] * len(r), idx, normal)


def soho(m, o):
    paths = (
        [(-139, -92, 12), (-99, -83, 14), (-54, -82, 14), (-7, -91, 12.5)],
        [(-149, -14, 14), (-73, -20, 15), (0, -36, 15.5), (86, -52, 13.75)],
        [(-70, 52, 18), (-13, 30, 16.6), (74, 13, 16.8), (140, 9, 14.8), (185, 11, 13)],
        [(3, 102, 12.5), (18, 79, 13), (56, 65, 12.5), (90, 71, 13.7), (138, 95, 12.2)],
    )
    # At the coarsest LOD keep the four curved bars and let gaps survive.
    if m.lod == 2:
        for i, path in enumerate(paths):
            p = train(curve(path, 3 if i < 2 else 4), 1)
            prism(m, p, -1.4, 39, 8, 10, 16)
        return
    for i, path in enumerate(paths):
        spine = curve(path, 13 if m.lod == 0 else 8)
        p = train(spine, 7 if not m.lod else 4)
        # The silver spandrels roll in above the tenth storey, with a dark
        # glazing band beneath each and pale roof ribbons following the bend.
        foot = resize(p, 0.979, 0.945)
        prism(m, foot, -1.4, 5.3, 9, 1, 16)
        prism(m, p, 5.3, 35, 8, 8, 25)
        top = resize(p, 0.985, 0.970)
        last = resize(p, 0.962, 0.932)
        taper(m, p, top, 35, 37.7, 25)
        taper(m, top, last, 37.7, 39.4, 16)
        m.cap(shape_rings(last), 39.4, 25)
        for j in range(0, 9, 1 if not m.lod else 2):
            z = 5.28 + j * 3.687
            strip(m, p, z, 0.98, 16, 0.23)
            if not m.lod:
                strip(m, p, z + 1.01, 0.14, 22, 0.28)
                if j in (0, 4, 8):
                    strip(m, p, z + 0.84, 0.13, 34, 0.31)
        roof = spine.copy()
        roof[:, 2] *= 0.39
        roof[0, :2] += (spine[1, :2] - spine[0, :2]) * 0.47
        roof[-1, :2] += (spine[-2, :2] - spine[-1, :2]) * 0.47
        eye = train(roof, 4)
        prism(m, eye, 39.4, 39.86, 18, roof=24)
        if not m.lod:
            strip(m, eye, 39.68, 0.13, 22)
            mid = spine.copy()
            mid[:, 2] *= 0.11
            prism(m, train(mid[1:-1], 3), 39.86, 40.12, 22, roof=25)
            for j in range(1, len(spine) - 1):
                x, y = spine[j, :2]
                t = spine[j + 1, :2] - spine[j - 1, :2]
                n = t[::-1] * [-1, 1] / np.linalg.norm(t)
                span = n * spine[j, 2] * 0.84
                beam(m, (*(spine[j, :2] - span), 40.05), (*(spine[j, :2] + span), 40.05), 0.28, 16)
            # Dark fins between window modules, wrapping round both ends.
            fins(m, p, 5.24, 35.22, 3.51, 0.13, 0.14, 18, minimum=3.6, solid=False)
    bridges = (
        [(-117, -84), (-100, -61), (-79, -25), 24, 9.5],
        [(-44, -83), (-9, -65), (28, -40), 12, 8.3],
        [(-118, -16), (-89, 8), (-60, 46), 18.5, 7.7],
        [(-24, -28), (21, -7), (70, 12), 26.3, 8.2],
        [(-61, 53), (-23, 78), (8, 91), 11, 8.1],
        [(143, 9), (118, 41), (103, 78), 20.5, 8.1],
    )
    for a, b, c, z, w in bridges:
        sp = curve([(*a, w), (*b, w * 0.67), (*c, w)], 7 if not m.lod else 4)
        p = train(sp, 1)
        prism(m, p, z, z + 7.2, 8, 2, 16)
        underside(m, p, z, 25)
        for lo in (z, z + 6.5):
            strip(m, p, lo, 0.78, 16, 0.26)
        if not m.lod:
            strip(m, p, z + 3.25, 0.76, 16, 0.25)
            strip(m, p, z + 0.54, 0.18, 34, 0.31)
            for j in range(6):
                beam(m, (*sp[j, :2], z + 7.25), (*sp[j + 1, :2], z + 7.25), 0.52, 22)


def arena(m, o):
    # Elliptical auditorium, waisted base, flared bronze-coloured sunshade.
    p = outline(o)
    if m.lod == 2:
        prism(m, reduced(p, 3, 10), -1.23, 33.5, 21, roof=22)
        return
    p = reduced(p, 0.72 if not m.lod else 1.8, 24 if not m.lod else 14)
    base = resize(p, 0.88, 0.83)
    prism(m, base, -1.45, 8.2, 9, 2)
    prism(m, resize(p, 0.936, 0.902), 8.2, 30.75, 30, 1, 18)
    taper(m, p, resize(p, 0.961), 30.75, 32.81, 21)
    m.cap(shape_rings(resize(p, 0.961)), 32.81, 22)
    for a, b, at, L in edges(p):
        n = max(2, round(L / (1.16 if m.lod == 0 else 2.6)))
        for j in range(n):
            start = at(j / n)
            end = at((j + 0.65) / n)
            x, y = start
            lo = 8.05 + 1.99 * math.sin(x * 0.051 - y * 0.11)
            mat = 21 if j % 4 else 17
            if not m.lod:
                beam(m, (x * 0.91, y * 0.90, lo), (x, y, 30.78), 0.77, mat)
                if j % 4 == 2:
                    beam(m, (x * 0.925, y * 0.909, lo), (x * 1.008, y * 1.008, 30.6), 0.14, 33)
            else:
                panel(m, start, end, lo, 30.75, 0.16, mat)
    strip(m, p, 30.81, 0.21, 33, 0.42)
    lid = resize(p, 0.57, 0.53)
    prism(m, lid, 32.81, 34, 19, roof=25)
    if m.lod == 0:
        fins(m, base, 0.32, 8.15, 4.5, 0.41, 0.35, 21)
        strip(m, base, 7.81, 0.28, 33, 0.41)
        for x in (-12, -4, 4, 12):
            m.block(x, 0, 6.66, 11, 34, 34.63, 18, 26)
            m.block(x, 0, 6.73, 0.36, 34.63, 34.83, 25, 25)


def skylight(m, x, y, w, d, h, theta=0):
    shape = shift(rounded(w, d, min(w, d) * 0.39, 3), x, y, theta)
    prism(m, shape, h, h + 0.91, 25, roof=23)
    peak = resize(shape, 0.86, 0.58)
    taper(m, shape, peak, h + 0.91, h + 2.12, 23)
    m.cap(shape_rings(peak), h + 2.12, 24)
    if not m.lod:
        theta = math.radians(theta)
        for a in np.arange(-w * 0.32, w * 0.33, 3.4):
            offset = a * math.cos(theta), a * math.sin(theta)
            n = -d * 0.24 * math.sin(theta), d * 0.24 * math.cos(theta)
            c = x + offset[0], y + offset[1]
            beam(m, (c[0] + n[0], c[1] + n[1], h + 2.16), (c[0] - n[0], c[1] - n[1], h + 2.16), 0.25, 16)
        strip(m, shape, h + 0.1, 0.18, 33, 0.15)


def shopping(m, o):
    hub = o["focus"] == "hub"
    w, d, h = o["dims"]
    n = o["floors"]
    p = outline(o).simplify(0.6)
    if m.lod == 2:
        prism(m, reduced(p, 3, 16), -1.42, h, 9, n)
        return
    cladding = 17 if hub else 16
    # Strips of warm metal modules interspersed with recessed glazing.
    prism(m, p, -1.4, 8.06, 9, 2, 18)
    prism(m, p, 8.06, h - 0.41, 9, n - 2, 14)
    ledge(m, p, h - 0.5, 0.64, cladding)
    for a, b, at, L in edges(p):
        if L < 6:
            continue
        bays = max(1, round(L / (5.1 if hub else 7.6)))
        for j in range(bays):
            if (j + (1 if hub else 3)) % 7 >= 5:
                continue
            k = at((j + 0.02) / bays)
            right = at((j + 0.94) / bays)
            top = h - 0.55 - 1.6 * math.sin(j * 0.51)
            shade = (21, 21, 17, 16, 17)[j % 5] if hub else (16, 25, 16, 16, 17)[j % 5]
            lo = 8 + (0.85 if j % 4 else 1.22)
            if m.lod == 0:
                m.rib(k, right, 0.66, lo, top, shade, shade)
                if j % 6 == 2:
                    panel(m, k, right, lo + 0.59, top - 0.64, 0.78, 24)
                for t in (0.17, 0.38, 0.59, 0.8):
                    r = at((j + t) / bays)
                    s1 = at((j + t + 0.026) / bays)
                    panel(m, r, s1, lo + 0.13, top - 0.13, 0.73, 19 if j % 4 else 33)
            else:
                panel(m, k, right, lo, top, 0.67, shade)
        if L >= 39:
            m.rib(at(0.28), at(0.63), 2.6, 5.61, 6.37, 19, 25)
            panel(m, at(0.28), at(0.63), 5.67, 5.97, 2.68, 33)
    strip(m, p, h - 0.66, 0.22, 33, 0.73)
    strip(m, p, 8, 0.81, 19, 0.61)
    if hub:
        # The lettering faces the interchange at the east end.
        panel(m, (98.77, -61), (98.77, -20), 16.1, 26.25, 1.1, 19)
        letters(m, "THE HUB", (98.77, -60), (98.77, -21), 18.42, 5.4, 1.45, 32)
        skylight(m, 16, -40, 98, 24, h + 0.15, 2)
        skylight(m, -59, 9, 94, 21, h + 0.15, 89)
    elif w > 145:
        skylight(m, -29, 4, 91, 21, h + 0.15, -7)
        skylight(m, 46, -11, 45, 16, h + 0.15, 42)
    else:
        skylight(m, 5, 0, 51, 19, h + 0.15, 38)
    if not m.lod:
        strip(m, p, 8.59, 0.19, 33, 0.79)
        fins(m, p, 0.16, 7.92, 5.73, 0.55, 0.43, 22)
        # Keep roof equipment in the actual plan, clear of the skylights.
        usable = p.buffer(-5)
        for x in np.arange(-w / 2 + 13, w / 2 - 10, 21):
            for y in np.arange(-d / 2 + 11, d / 2 - 9, 16.4):
                if not usable.contains(s.Point(x, y)) or m.rng.random() < 0.65:
                    continue
                if hub and (-59 < y < -22 or abs(x + 59) < 20):
                    continue
                if not hub and (abs(y) < 21 or w < 145):
                    continue
                m.block(x, y, 14, 7, h + 0.15, h + 1.67, 22, 25)
                for t in (-4.23, 0, 4.23):
                    m.block(x + t, y, 3.25, 6, h + 1.67, h + 2.01, 18, 26)


def glazed(m, o):
    w, d, h = o["dims"]
    form = o["focus"]
    p = outline(o)
    levels = o["floors"]
    # The western trade-centre parcel wraps a north-facing open court.
    if form == "ftz_w":
        p = p.difference(s.box(-w * 0.56, -d * 0.22, w * 0.27, d * 0.21))
    trade = form.startswith("ftz")
    if m.lod == 2:
        prism(m, p if form == "ftz_w" else reduced(p, 2, 16), -1.42, h, 8, levels)
        return
    p = p.simplify(0.82)
    trim = 16 if trade else (22 if w > 75 else 17)
    top = h - (0.78 if trade else 2.41)
    prism(m, p, -1.41, 5.6, 9)
    prism(m, p, 5.6, top, 8, levels - 1)
    prism(m, p, top, h, trim if trade else 30, roof=14)
    ledge(m, p, h - 0.32, 0.64, trim)
    strip(m, p, 5.32, 0.45, trim, 0.54)
    for i in range(1, levels - 1):
        z = 5.6 + i * (top - 5.6) / (levels - 1)
        if not m.lod or i % 2 == 1:
            strip(m, p, z - 0.33, 0.97 if trade else 0.49, trim, 0.18)
    if not m.lod:
        fins(m, p, 5.48, top + 0.09, 5.76 if trade else 4.11, 0.54, 0.34, trim)
        strip(m, p, h - 0.64, 0.18, 34, 0.44)
        strip(m, p, 5.56, 0.16, 33, 0.66)
        for a, b, at, L in edges(p):
            if L < 32:
                continue
            m.rib(at(0.30), at(0.55), 2.53, 4.62, 4.94, 22, 25)
            for t in (0.05, 0.92):
                m.rib(at(t), at(t + 0.035), 0.62, 0, top + 0.25, 16, 16)
                panel(m, at(t + 0.009), at(t + 0.014), 5.35, top, 0.69, 34)
        if trade:
            if form == "ftz":
                for x in (-w * 0.406, w * 0.406):
                    for y in (-0.24 * d, 0.08 * d, 0.36 * d):
                        m.block(x, y, 10, 12, h + 0.33, h + 1.05, 22, 25)
                        for i in (-2.75, 2.75):
                            m.block(x + i, y, 3.6, 10, h + 1.05, h + 1.44, 22, 26)
            else:
                for x in (-23, 0, 23):
                    for y in (-28, 28):
                        m.block(x, y, 14, 6, h + 0.34, h + 1.21, 22, 26)
    rooftop(m, p, h + 0.33, 26, 16, 3)


def hotel(m, o):
    # Most hotels have individual occupied rooms. The main lobby and a
    # recessed row below the parapet break up the dark bedroom grids.
    w, d, h = o["dims"]
    form = o["focus"]
    p = outline(o).simplify(0.39)
    n = o["floors"]
    face = {"cordis": 5, "hotel": 5, "hyatt": 6, "indigo": 8, "inn": 3, "atour": 4}[form]
    trim = {"cordis": 22, "hotel": 16, "hyatt": 16, "indigo": 21, "inn": 17, "atour": 20}[form]
    if m.lod == 2:
        prism(m, reduced(p, 1.95, 17), -1.46, h, face, n)
        return
    base = 5.3 if n > 7 else 4.38
    prism(m, p, -1.35, base, 9)
    prism(m, p, base, h - 1.72, face, n - 1)
    prism(m, p, h - 1.72, h, trim, roof=14)
    ledge(m, p, h - 0.26, 0.59, trim)
    strip(m, p, base - 0.45, 0.64, trim, 0.44)
    if form in ("cordis", "indigo", "hyatt"):
        for i in range(1, n - 1, 2 if m.lod else 1):
            strip(m, p, base + i * (h - 1.72 - base) / (n - 1) - 0.26, 0.57, trim, 0.29)
    if not m.lod:
        strip(m, p, h - 1.73, 0.21, 33, 0.36)
        strip(m, p, base - 0.38, 0.15, 33, 0.53)
        for a, b, at, L in edges(p):
            if L < 9:
                continue
            bays = max(2, round(L / (5.8 if form in ("hyatt", "inn") else 4.2)))
            for j in range(bays):
                u = at((j + 0.04) / bays)
                v = at((j + (0.22 if form != "indigo" else 0.47)) / bays)
                m.rib(u, v, 0.38, base, h - 1.69, trim, trim)
                if form in ("indigo", "cordis") and j % 3 == 1:
                    panel(m, u, at((j + 0.08) / bays), base, h - 1.71, 0.51, 33)
            if L >= 23:
                m.rib(at(0.30), at(0.73), 2.28, base - 1.38, base - 0.82, 19, 22)
                panel(m, at(0.30), at(0.73), base - 1.38, base - 1.20, 2.38, 33)
                for u in (0.32, 0.71):
                    x, y = at(u)
                    m.block(x, y, 0.77, 0.77, -0.8, base - 0.82, trim, trim)
            if form in ("hyatt", "atour"):
                panel(m, at(0.74), at(0.99), h - 5.85, h - 0.93, 0.57, 19)
                panel(m, at(0.75), at(0.97), h - 3.62, h - 3.16, 0.61, 33)
    rooftop(m, p, h + 0.35, 17, 9, 3)


def sofitel(m, o):
    p = outline(o).simplify(0.7)
    if m.lod == 2:
        prism(m, reduced(p, 2.2, 17), -1.5, 33.57, 10, 8)
        return
    # Mansard roof behind an ivory cornice and projecting pavilion caps.
    prism(m, p, -1.5, 6.6, 9)
    prism(m, p, 6.6, 28.64, 10, 6)
    ledge(m, p, 6.19, 0.71, 16, 0.55)
    ledge(m, p, 28.46, 0.82, 16, 0.58)
    # Inset each roof edge along its own outward normal. This avoids
    # narrowing the inner court as a global building scale would do.
    prism(m, p, 29.28, 33.2, 19, roof=26)
    for a, b, at, L in edges(p):
        if L < 4.5:
            continue
        dx, dy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        u, v, ur, vb = uvbox(30)
        m.face(
            [
                (a[0] + 0.56 * dy, a[1] - 0.56 * dx, 29.28),
                (b[0] + 0.56 * dy, b[1] - 0.56 * dx, 29.28),
                (b[0] + 0.03 * dy, b[1] - 0.03 * dx, 33.24),
                (a[0] + 0.03 * dy, a[1] - 0.03 * dx, 33.24),
            ],
            [(u, vb), (ur, vb), (ur, v), (u, v)],
        )
        if L < 17:
            continue
        if not m.lod:
            n = round(L / 4.6)
            for j in range(n):
                m.rib(at((j + 0.06) / n), at((j + 0.19) / n), 0.36, 6.89, 28.39, 16, 16)
                if j % 2 == 0:
                    m.rib(at((j + 0.3) / n), at((j + 0.86) / n), 0.80, 29.4, 32.3, 10, 19)
                    m.rib(at((j + 0.27) / n), at((j + 0.91) / n), 0.94, 32.3, 32.76, 17, 19)
            m.rib(at(0.30), at(0.69), 1.73, 5.3, 5.87, 19, 22)
        if L > 34:
            k, right = at(0.41), at(0.59)
            m.rib(k, right, 0.91, 0, 28.72, 16, 17)
            a1, b1 = (k[0] + 0.95 * dy, k[1] - 0.95 * dx), (right[0] + 0.95 * dy, right[1] - 0.95 * dx)
            m.wall(a1, b1, 6.89, 28.46, 10, 6)
            panel(m, at(0.41), at(0.59), 28.72, 29.24, 1.13, 16)
    if not m.lod:
        strip(m, p, 28.36, 0.17, 33, 0.77)
        strip(m, p, 6.43, 0.16, 33, 0.65)
        for z in (10.24, 17.65, 25.11):
            strip(m, p, z, 0.27, 17, 0.49)
    rooftop(m, p, 33.2, 19, 11, mat=19)


def duty(m, o):
    """Approximate the white roof and compact core within the much larger lot."""
    p = ring(122, 122, 8, 0, 0, math.pi / 8)
    if m.lod == 2:
        prism(m, p, -1.48, 18, 11, 2, 25)
        m.block(0, 0, 42, 143, 0, 12, 11, 25, 2)
        return
    prism(m, p, -1.43, 14.4, 11, 2, 25)
    skylight(m, 0, 0, 64, 19, 18.62, 90)
    taper(m, p, resize(p, 0.84), 14.4, 18.61, 16)
    m.cap(shape_rings(resize(p, 0.84)), 18.61, 25)
    for sy in (-1, 1):
        m.block(0, 56 * sy, 39, 32, -1.4, 12.73, 11, 16, 2)
        m.block(0, 69 * sy, 46, 14, 6.3, 7.11, 18, 25)
        if m.lod == 0:
            for x in np.arange(-16, 19, 5.7):
                m.block(x, 72 * sy, 4, 0.24, -1.4, 5.03, 19, 22)
                m.block(x, 72.18 * sy, 2.5, 0.25, 5.25, 5.58, 32, 32)
    strip(m, p, 13.64, 0.72, 23, 0.37)
    if m.lod == 0:
        for i, (a, b, at, L) in enumerate(edges(p)):
            if abs(a[0] - b[0]) > L * 0.97:
                continue
            m.rib(at(0.07), at(0.93), 3.56, 6.08, 6.76, 18, 25)
            panel(m, at(0.07), at(0.93), 6.04, 6.21, 3.61, 34)
            for j in range(6):
                panel(m, at((j + 0.21) / 6), at((j + 0.83) / 6), 0, 4.97, 0.32, 26)
        for sign in (-1, 1):
            for y in (-17, -4, 9, 22):
                m.block(sign * 27, y, 17.82, 7.1, 18.61, 18.78, 25, 23)
                for i in range(5):
                    m.block(sign * (21 + 3.1 * i), y, 0.26, 7.1, 18.78, 18.89, 16, 16)


def warehouse(m, o):
    w, d, h = o["dims"]
    twin = o["focus"] == "depot"
    # Rotate each pair of long loading halls into its own parcel grid.
    blocks = (
        [(-w * 0.266, 0, w * 0.427, d), (w * 0.266, 0, w * 0.427, d * 0.98)] if twin else [(0, 0, w, d)]
    )
    for x, y, a, b in blocks:
        p = polygon(rect(a, b, x, y))
        if m.lod == 2:
            prism(m, p, -1.49, h - 0.94, 11, 2, 25)
            continue
        prism(m, p, -1.46, h - 1.1, 11, 2, 25)
        strip(m, p, h - 2.27, 1.32, 23, 0.23)
        strip(m, p, 7.51, 0.65, 16, 0.21)
        # Roof cassettes, narrow clerestories, vents and long loading canopies.
        for start, end, at, L in edges(p):
            if L < max(a, b) * 0.95:
                continue
            m.rib(at(0.045), at(0.937), 3.66, 6.74, 7.32, 22, 25)
            if m.lod:
                continue
            k = round(L / 7.83)
            for j in range(1, k - 1):
                u, v = at((j + 0.095) / k), at((j + 0.84) / k)
                m.rib(u, v, 0.48, -0.38, 5.5, 18, 25)
                panel(m, at((j + 0.15) / k), at((j + 0.79) / k), 0.15, 5.23, 0.53, 26 if j % 5 else 22)
                panel(m, u, v, 5.33, 5.54, 0.52, 33 if j % 6 == 0 else 34)
                if j % 2 == 0:
                    panel(m, u, v, 6.84, 7.04, 3.72, 32 if j % 3 else 33)
        if twin:
            for j in range(5):
                cx = x + (j - 2) * a * 0.18
                m.block(cx, y, a * 0.147, b * 0.91, h - 1.10, h - 0.74, 25, 16)
                if not m.lod:
                    for k in range(4):
                        m.block(cx, y + (k - 1.5) * b * 0.216, 3.15, b * 0.141, h - 0.74, h - 0.44, 18, 23)
        else:
            for j in range(4):
                cy = y + (j - 1.5) * b * 0.24
                m.block(x, cy, a * 0.976, b * 0.229, h - 1.1, h - 0.86, 17, 16)
                if not m.lod:
                    for k in range(8):
                        m.block(x + (k - 3.5) * a * 0.117, cy, a * 0.084, 2.45, h - 0.86, h - 0.51, 22, 23)
        if not m.lod:
            fins(m, p, 7.88, h - 2.11, 10.72, 0.57, 0.23, 16, solid=False)
            for j in (-1, 1):
                for k in (-1, 1):
                    m.block(x + j * a * 0.41, y + k * b * 0.38, 6, 5, h - 0.74, h + 0.55, 22, 16)
                    m.block(x + j * a * 0.41, y + k * b * 0.38, 4.82, 3.8, h + 0.55, h + 0.84, 19, 26)


def east(m, o):
    """Shanghai East main hall as a work in progress, late 2026.

    A 390 × 335 m curved roof. Use staggered rows to suggest the 119
    structural diamonds; the unfinished west bay exposes its trusses.
    """
    p = rounded(333, 249, 14, 1)
    if m.lod == 2:
        prism(m, p, -1.43, 31.2, 8, 4, 25)
        m.block(0, 0, 386, 279, 30, 35.6, 25, 16)
        m.block(0, 0, 42, 315, 0, 26, 9, 25, 3)
        return
    stone = rounded(358, 296, 13, 2)
    prism(m, stone, -1.5, 11.1, 22, roof=17)
    prism(m, p, 11.1, 32.6, 30, roof=19)
    strip(m, stone, 10.81, 0.49, 25, 0.36)
    strip(m, p, 20.61, 0.65, 22, 0.33)
    fins(m, p, 11.1, 32.6, 6.1, 0.85, 0.37, 22, solid=False)

    # Double curvature with higher flared tips at the ends. Each quad has
    # non-coplanar corners, so calculate the two triangle normals separately.
    def z(x, y):
        return (
            34.8
            + 4.9 * (x / 195) ** 2
            + 2.8 * (y / 167.5) ** 2
            - 3.8 * math.cos(x * 0.026) * (y / 167.5) ** 2
        )

    def part(x, y):
        return (x, y * (0.80 + 0.20 * (abs(x) / 195) ** 3))

    def roof(poly, off, mat):
        r = [(*part(x, y), z(x, y) + off) for x, y in poly]
        u, v, ur, vb = uvbox(mat)
        for j in range(2, len(r)):
            m.face([r[0], r[j - 1], r[j]], [(u, vb), (ur, vb), (ur, v)])

    dx, dy = 390 / 18, 335 / 16
    # The underlay stops at the west end where the structural steel is visible.
    for i in range(9):
        for j in range(5):
            x, y = -195 + dx * 2 * i, -167.5 + 67 * j
            if i > 0:
                roof(rect(dx * 2, 67, x + dx, y + 33.5), -0.72, 25)
            if j in (0, 4):
                a = -167.5 if j == 0 else 167.5
                u, v = part(x, a), part(x + dx * 2, a)
                beam(m, (*u, z(x, a) - 1.72), (*v, z(x + dx * 2, a) - 1.72), 2.62, 25)

    def scallop(points, glass):
        # Sloping metal shoulders around each of the raised rooflights.
        x, y = points[0][0] + dx, points[0][1]

        def vertex(p, r, h):
            a, b = p
            a, b = x + (a - x) * r, y + (b - y) * r
            return (*part(a, b), z(a, b) + h)

        def section(i, r, h):
            return vertex(points[i % 4], r, h)

        rad = 0.68 if glass else 0.48
        ht = 2.48 if glass else 0.91
        for k in range(4):
            u, v, rr, b = uvbox(16 if k % 2 else 25)
            m.face(
                [
                    section(k, 1, 0.26),
                    section(k + 1, 1, 0.26),
                    section(k + 1, rad, ht),
                    section(k, rad, ht),
                ],
                [(u, b), (rr, b), (rr, v), (u, v)],
            )
        mat = 24 if glass else 25
        u, v, rr, b = uvbox(mat)
        corners = [section(k, rad, ht) for k in range(4)]
        m.face(corners, [(u, b), (rr, b), (rr, v), (u, v)])
        if not m.lod:
            if glass:
                for a, b in zip(corners, corners[1:] + corners[:1]):
                    beam(m, a, b, 0.59, 16)
                for k in range(2):
                    beam(m, corners[k], corners[k + 2], 0.55, 25)
            else:
                u, v, rr, b = uvbox(17)
                m.face([section(k, 0.29, ht + 0.12) for k in range(4)], [(u, b), (rr, b), (rr, v), (u, v)])

    for i in range(17):
        for j in range(7):
            x = (i - 8) * dx
            y = (2 * j - 6 + i % 2) * dy
            points = [(x - dx, y), (x, y - dy), (x + dx, y), (x, y + dy)]
            skeleton = i < 2
            glass = (i % 2 == 0 and j == 3) or (i == 6 and j in (1, 2, 4, 5))
            if skeleton:
                for a, b in zip(points[:2], points[1:3]):
                    beam(m, (*part(*a), z(*a)), (*part(*b), z(*b)), 1.38, 25)
                    if not m.lod:
                        beam(m, (*part(*a), z(*a) - 2.82), (*part(*b), z(*b) - 2.82), 1.25, 22)
                        mid = tuple((c + d) / 2 for c, d in zip(a, b))
                        for end in (a, b):
                            beam(m, (*part(*end), z(*end) - 2.82), (*part(*mid), z(*mid)), 0.65, 16)
                if not m.lod:
                    for k in (2, 3):
                        if i == 0 and k == 2 or i == 1 and k == 3 and j < 6:
                            continue
                        a, b = points[k], points[(k + 1) % 4]
                        beam(m, (*part(*a), z(*a)), (*part(*b), z(*b)), 1.43, 22)
            elif glass or not m.lod:
                scallop(points, glass)
            else:
                roof(points, 0.30, 16)
    # Entrance columns split into Y supports below both eaves.
    for side in (-1, 1):
        for y in np.arange(-125, 126, 41.6):
            x = 178 * side
            beam(m, (x, y, 0), (x, y, 18), 3.53, 25)
            for sgn in (-1, 1):
                beam(m, (x, y, 17), (x + side * 9.4, y + sgn * 16.1, z(x, y) - 0.88), 2.62, 16)
        if not m.lod:
            for j in range(10):
                x = side * 166.72
                y = (j - 4.5) * 20.35
                m.block(x, y, 0.44, 13.26, 12.4, 16.33, 24, 22)
                m.block(x, y, 0.53, 10.31, 16.36, 16.73, 33 if j % 4 == 2 else 22, 22)
            for y in (-128, 128):
                m.block(side * 135, y, 14, 25, 11.1, 26.5, 36, 22)
                for k in range(4):
                    m.block(side * 135, y, 15, 26, 12 + 4 * k, 12.4 + 4 * k, 17, 25)
        for x in range(-140, 146, 28):
            beam(m, (x, 132 * side, 8), (x, 132 * side, 32.3), 2.2, 25)
    if not m.lod:
        for i in range(8):
            x = 140 - i * 34
            for sign in (-1, 1):
                yy = 122 * sign
                # Sparse temporary works lights. No floodlight/point sources.
                m.block(x, yy, 18, 5, 0.15, 12.1, 22, 25)
                m.block(x, yy + sign * 2.56, 7, 0.22, 11.63, 11.92, 32 if i % 3 == 0 else 18, 18)
