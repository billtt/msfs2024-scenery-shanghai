"""Parametric Shanghai facades. Each atlas tile has a 16-pixel mip gutter.
All bays are painted at final resolution. There are no external texture inputs.
"""

import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

SIZE = 2048
TILE = 512
PAD = 16
PITCH = 30
SIDE = 480
FILES = ["SH24_CITY_ALBD.png", "SH24_CITY_EMIS.png", "SH24_CITY_COMP.png"]
# Plaster, balcony/spandrel, glass, approximate window occupancy
MATERIALS = [
    ((199, 183, 156), (174, 130, 98), (67, 81, 86), 0.38),
    ((188, 183, 168), (133, 148, 149), (70, 84, 91), 0.32),
    ((142, 91, 73), (177, 149, 117), (65, 72, 72), 0.31),
    ((206, 197, 174), (151, 133, 112), (69, 80, 85), 0.32),
    ((199, 180, 153), (143, 118, 93), (67, 81, 92), 0.36),
    ((207, 204, 194), (97, 117, 130), (54, 75, 91), 0.42),
    ((155, 146, 133), (86, 83, 81), (59, 72, 78), 0.29),
    ((197, 172, 143), (150, 93, 74), (82, 98, 106), 0.14),
    ((109, 130, 143), (76, 99, 114), (60, 91, 109), 0.26),
    ((145, 149, 148), (113, 119, 121), (69, 81, 91), 0.22),
    ((176, 169, 153), (214, 206, 188), (61, 71, 77), 0.31),
    ((172, 172, 165), (116, 136, 146), (75, 94, 100), 0.09),
]
# Small materials use sub-regions of the last tile. They keep the primitive count at one.
SWATCHES = [
    (199, 193, 177),
    (164, 158, 142),
    (99, 104, 105),
    (63, 70, 76),
    (159, 102, 78),
    (193, 164, 128),
    (114, 123, 125),
    (96, 128, 154),
    (63, 83, 102),
    (183, 181, 166),
    (85, 87, 84),
    (144, 137, 124),
    (196, 187, 160),
    (156, 149, 139),
    (84, 103, 113),
    (48, 53, 58),
]
OFF = (0, 0, 0)
WALL = (246, 213, 0)
GLASS = (248, 86, 114)
PANEL = (245, 157, 64)

# Eight small swatches share two previously unused trim cells. They include
# luminous lettering, edge strips, safety mesh and roof planting.
EXTRA = [
    ((245, 245, 237), (250, 248, 240)),
    ((209, 187, 134), (246, 178, 88)),
    ((154, 181, 194), (130, 201, 241)),
    ((178, 54, 39), (242, 40, 12)),
    ((101, 126, 129), OFF),
    ((118, 126, 78), OFF),
    ((210, 128, 41), OFF),
    ((124, 75, 59), OFF),
    ((193, 183, 159), (230, 168, 71)),
    ((44, 68, 101), (166, 194, 242)),
    ((175, 144, 121), OFF),
    ((163, 153, 147), OFF),
]


def extra_cell(j):
    if 8 <= j < 12:
        return (j - 8) * 120, 60
    if j not in range(8):
        raise ValueError("Unknown trim swatch")
    return 360 + (j % 2) * 60, 240 + (j // 2) * 60


def tenants(idx, occupancy):
    """Window RGB in sRGB. Neighbours often share a tenant, not a dimmer."""
    rng = random.Random(17209 + idx * 101)
    office = idx in (8, 9)
    ribbon = idx in (7, 11)
    warm = [(255, 145, 67), (255, 176, 89), (255, 191, 123), (255, 205, 151), (255, 219, 178)]
    neutral = [(255, 229, 204), (254, 241, 226), (238, 232, 216)]
    cool = [(205, 229, 255), (182, 215, 249), (229, 239, 255)]
    for j in range(16):
        overnight = office and j % 7 == idx % 7
        closed = office and (j + idx) % 6 in (1, 4)
        floor = (
            rng.uniform(0.54, 0.82) if overnight else 0.0 if closed else occupancy * rng.uniform(0.55, 1.55)
        )
        floor_tone = rng.choice(cool + neutral + warm[-1:])
        floor_brightness = rng.uniform(0.56, 0.97)
        left = 0
        for i in range(16):
            if left == 0:
                left = rng.choice((3, 4, 5, 7) if office else (2, 3, 4) if ribbon else (1, 2, 2, 2, 3))
                tone = (
                    floor_tone
                    if office and rng.random() < 0.83
                    else rng.choice(
                        (cool + neutral) if (office or ribbon) else (warm * 2 + neutral + cool[:2])
                    )
                )
                occupied = rng.random() < floor * (1.16 if not office else 1.04)
                gain = floor_brightness if office else 0.40 + 0.60 * rng.random() ** 0.74
            left -= 1
            if occupied and rng.random() > (0.07 if office else 0.16):
                level = min(1, gain * rng.uniform(0.85, 1.1) if office else gain * rng.uniform(0.62, 1.12))
                if not office and rng.random() < 0.23:
                    tone = rng.choice(warm + neutral + cool)
            elif rng.random() < 0.08 and not closed:
                level = rng.uniform(0.11, 0.36)
            else:
                level = 0
            yield mul(tone, level)


def mul(c, m):
    return tuple(min(255, max(0, int(v * m))) for v in c)


def facade(idx, maps):
    al, em, co = map(ImageDraw.Draw, maps)
    rng = random.Random(571 + idx)
    base, trim, glass, occupancy = MATERIALS[idx]
    office = idx in (8, 9)
    modern = idx in (4, 5, 6)
    heritage = idx == 10
    lane = idx == 2
    old = idx in (0, 1)
    ribbon = idx in (7, 11)
    windows = tenants(idx, occupancy)
    for j in range(16):
        shade = rng.uniform(0.89, 1.04)
        for i in range(16):
            ox = i * PITCH
            oy = j * PITCH

            def rect(x0, y0, x1, y1, color, surface=WALL, light=OFF):
                coords = (ox + x0, oy + y0, ox + x1, oy + y1)
                al.rectangle(coords, color)
                em.rectangle(coords, light)
                co.rectangle(coords, surface)

            col = mul(base, 0.97 + (0.07 if i % 4 in (1, 2) else 0))
            rect(0, 0, 29, 29, col)
            if lane:
                for y in range(2, 30, 3):
                    rect(0, y, 29, y, mul(base, 0.88))
                    for x in range((y // 3 % 2) * 4, 30, 9):
                        rect(x, y - 2, x, y, mul(base, 0.82))
            if heritage:
                for y in range(4, 30, 6):
                    rect(0, y, 29, y, mul(base, 0.88))
            color = next(windows)
            balcony = (old and i % 3 == 1) or (modern and i % 4 in (1, 2))
            if office:
                x0, x1, y0, y1 = 1, 28, 3, 24
                rect(0, 0, 29, 29, trim, PANEL)
                rect(0, 0, 29, 0, mul(base, 1.35), PANEL)
                rect(0, 26, 29, 27, mul(trim, 0.70), PANEL)
                if i % 4 == 0:
                    rect(0, 0, 1, 29, mul(base, 1.35), PANEL)
            elif ribbon:
                x0, x1, y0, y1 = 1, 28, 6, 19
                rect(0, 22, 29, 27, trim)
                rect(0, 0, 29, 1, mul(base, 0.8))
            elif heritage or lane:
                x0, x1, y0, y1 = (6, 22, 5, 24) if heritage else (6, 21, 6, 21)
                rect(x0 - 2, y0 - 2, x1 + 2, y1 + 2, trim)
                rect(0, 27, 29, 29, mul(trim, 0.88))
                rect(0, 0, 29, 1, mul(base, 0.68))
            else:
                x0, x1, y0, y1 = (1, 28, 4, 23) if balcony else (6, 22, 5, 21)
                if modern:
                    x0 -= 0 if balcony else 2
                    x1 += 0 if balcony else 1
                    y1 += 2
                    if i % 4 == 0:
                        rect(0, 0, 3, 29, trim)
                        rect(3, 0, 4, 29, mul(trim, 0.72))
                if i % 4 == 3 and old:
                    rect(26, 0, 28, 29, mul(base, 0.76))
            # Ambient occlusion under a sill, frame and one or two drawn curtains.
            rect(x0 - 1, y0 - 1, x1 + 1, y1 + 1, mul(glass, 0.59), (150, 182, 0))
            pane = mul(glass, shade * rng.uniform(0.69, 1.34))
            rect(x0, y0, x1, y1, pane, GLASS, color)
            split = (x1 + x0) // 2
            if not office and rng.random() < 0.53:
                side = rng.choice([x0, x1 - 4])
                rect(side, y0, side + 4, y1, mul(base, rng.uniform(0.49, 0.84)), PANEL, mul(color, 0.48))
            if rng.random() < (0.64 if office else 0.40):
                h = rng.randint(1, 8)
                rect(x0, y0, x1, y0 + h, mul(pane, 1.35), PANEL, mul(color, 0.46))
            rect(x0, y0, x1, y0 + 1, mul(pane, 0.56), (148, 92, 80), mul(color, 0.34))
            frame = mul(base, 0.62 if office else 0.73)
            rect(split, y0, split, y1, frame, PANEL)
            if balcony or office or ribbon:
                rect(x0 + 6, y0, x0 + 6, y1, frame, PANEL)
                rect(x1 - 6, y0, x1 - 6, y1, frame, PANEL)
            if not office:
                rect(x0, y0 + 5, x1, y0 + 5, frame, PANEL)
                rect(x0 - 1, y1 + 1, x1 + 1, y1 + 1, mul(base, 1.09))
                rect(x0 - 1, y1 + 2, x1 + 1, y1 + 2, mul(base, 0.66), (168, 211, 0))
            if balcony:
                rect(0, 23, 29, 27, trim)
                rect(0, 22, 29, 22, mul(base, 1.13))
                rect(0, 28, 29, 29, mul(trim, 0.63), (150, 225, 0))
                if idx != 0:
                    for x in range(1, 29, 4):
                        rect(x, 19, x, 22, frame, PANEL)
                    rect(0, 18, 29, 18, mul(frame, 0.68), PANEL)
            elif old or modern or lane:
                if rng.random() < 0.52:
                    rect(20, 22, 28, 27, mul(base, 0.59), (152, 222, 0))
                    rect(20, 21, 27, 25, (186, 182, 166), PANEL)
                    rect(21, 22, 24, 24, (103, 108, 106), PANEL)
            if heritage:
                rect(0, 26, 29, 27, mul(trim, 1.07))
            if idx == 9:
                rect(28, 0, 29, 29, (153, 149, 138), PANEL)


def roof(idx, maps):
    al, em, co = map(ImageDraw.Draw, maps)
    rng = random.Random(173 + idx)
    base = {12: (150, 81, 59), 13: (83, 93, 101), 14: (144, 140, 129)}.get(idx)
    if idx == 15:
        for i, col in enumerate(SWATCHES):
            x = (i % 4) * 120
            y = (i // 4) * 120
            box = (x, y, x + 119, y + 119)
            al.rectangle(box, col)
            co.rectangle(box, WALL if i < 6 else GLASS if i in (8, 14) else PANEL)
            if i in (12, 13):
                em.rectangle(box, (156, 112, 67) if i == 12 else (72, 94, 113))
            if i == 8:
                for k in range(0, 120, 10):
                    al.line((x + k, y, x + k, y + 119), (130, 146, 152))
                    al.line((x, y + k, x + 119, y + k), (115, 132, 142))
        for j, (rgb, light) in enumerate(EXTRA):
            x, y = extra_cell(j)
            box = (x, y, x + 59, y + 59)
            al.rectangle(box, rgb)
            em.rectangle(box, light)
            co.rectangle(box, PANEL if j < 4 else WALL)
            if j == 8:
                # Soft, upward grazing light on individual crown pilasters.
                for row in range(60):
                    t = max(0, min(1, (row - 8) / 43))
                    em.line((x, y + row, x + 59, y + row), mul(light, t**1.45))
            if j in (10, 11):
                for k in range(0, 60, 10):
                    al.line((x, y + k, x + 59, y + k), mul(rgb, 0.86))
                    for col in range((k // 10 % 2) * 10, 60, 20):
                        al.line((x + col, y + k, x + col, min(y + k + 10, y + 59)), mul(rgb, 0.94))
            if j == 4:
                for k in range(1, 60, 5):
                    al.line((x + k, y, x + k, y + 59), (145, 162, 160))
                    al.line((x, y + k, x + 59, y + k), (154, 164, 163))
        return
    al.rectangle((0, 0, 479, 479), base)
    co.rectangle((0, 0, 479, 479), WALL)
    if idx in (12, 13):
        for x in range(0, 480, 6):
            al.rectangle((x, 0, x + 1, 479), mul(base, 0.78))
            al.rectangle((x + 2, 0, x + 3, 479), mul(base, 1.1))
        for y in range(0, 480, 7):
            al.line((0, y, 479, y), mul(base, 0.82))
        al.rectangle((0, 0, 479, 5), mul(base, 1.19))
        al.rectangle((0, 6, 479, 8), mul(base, 0.72))
        # A second, more weathered clay or slate in the lower half.
        dark = np.asarray(maps[0])[252:].astype("f4")
        dark *= [0.74, 0.86, 0.91] if idx == 12 else [1.19, 1.12, 1.03]
        maps[0].paste(Image.fromarray(dark.astype("u1")), (0, 252))
        al.rectangle((0, 257, 479, 261), mul(base, 0.9))
    else:
        for x in range(0, 480, 40):
            for y in range(0, 480, 40):
                al.rectangle(
                    (x, y, x + 39, y + 39), mul(base, rng.uniform(0.95, 1.04)), outline=mul(base, 0.82)
                )
        for i in range(10):
            v = mul(base, 0.58 + i * 0.039)
            al.rectangle((i, i, 479 - i, 479 - i), outline=v)
        for _ in range(14):
            x, y = rng.randint(30, 386), rng.randint(35, 387)
            al.rectangle((x, y, x + 35, y + 16), (96, 96, 90))
            al.rectangle((x + 2, y - 3, x + 37, y + 12), (177, 176, 166))
            al.rectangle((x + 5, y, x + 33, y + 10), (120, 123, 120))
            for a in range(7):
                al.line((x + 6 + a * 4, y, x + 6 + a * 4, y + 10), (157, 160, 152))


def build(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    arrays = [np.zeros((SIZE, SIZE, 3), np.uint8) for _ in FILES]
    for idx in range(16):
        maps = [Image.new("RGB", (SIDE, SIDE), bg) for bg in [(188, 174, 164), OFF, WALL]]
        (facade if idx < 12 else roof)(idx, maps)
        x = (idx % 4) * TILE
        y = (idx // 4) * TILE
        for k, img in enumerate(maps):
            tile = np.asarray(img)
            if k == 0:
                rng = np.random.default_rng(112 + idx)
                weather = rng.normal(0, 2, (120, 120, 1)).astype(np.int16).repeat(4, 0).repeat(4, 1)
                tile = np.clip(tile + weather, 0, 255).astype("u1")
            arrays[k][y : y + TILE, x : x + TILE] = np.pad(
                tile, ((PAD, PAD), (PAD, PAD), (0, 0)), mode="edge"
            )
    for name, a in zip(FILES, arrays):
        Image.fromarray(a).save(out / name, compress_level=6)
    return arrays


if __name__ == "__main__":
    build("cache/texture")
