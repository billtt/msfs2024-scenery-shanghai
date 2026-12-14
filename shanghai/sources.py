"""Clean, reconcile and label mapped and remotely sensed buildings."""

import csv
import re

import numpy as np
import rasterio
import shapely as s
from pyproj import Transformer

from .extract import CACHE, load, save
from .geo import ll, project, rectangles, xy

LANDMARKS = re.compile(
    r"Global Harbor|环球港双子|上海中心大厦|上海环球金融中心|金茂大厦|东方明珠电视塔|金光中心|张江科技门|白玉兰广场|国家会展中心|"
    r"上海大厦$|上海海关|上海邮政总局|四行仓库|国际饭店$|和平饭店|上海自然博物馆|上海展览中心|上海博物馆|上海海洋水族馆|"
    r"上海大剧院|上海大歌剧院|上海音乐厅|上海科技馆|上海图书馆|上海东方艺术中心|上海国际会议中心|上海市人民政府|上海城市规划展示馆|"
    r"中华艺术宫|世博源$|上海世博展览馆|梅赛德斯.奔驰文化中心|上海天文馆|龙美术馆|浦东美术馆|天安千树|上海国金中心|"
    r"上海世茂广场|明天广场|港汇恒隆|上海商城$|外滩中心$|体育场$|体育馆$|大球场$|足球场$|大教堂|主教座堂|龙华塔|"
    r"豫园商城|城隍庙$|外滩[0-9]+号|武康大楼|美琪大戏院|上海展览馆|上海犹太难民纪念馆|上海新国际博览中心|静安寺$|东方体育中心|"
    r"中国共产党第一次全国代表大会|中共一大会址|孙中山故居|鲁迅故居|宋庆龄故居|上海大世界|上海马戏城|杨浦大桥|南浦大桥",
    re.I,
)
PROTECTED_TYPES = {
    "stadium",
    "grandstand",
    "temple",
    "cathedral",
    "church",
    "mosque",
    "shrine",
    "chapel",
    "pagoda",
    "train_station",
    "transportation",
    "hangar",
    "tower",
    "bridge",
    "ferry_terminal",
    "storage_tank",
    "monument",
    "bunker",
    "silo",
}
# Additional conservative reservations around the river skyline visible in
# Shanghai City Times 2. These are OSM parcel names, not vendor object IDs.
RIVER_NAMES = {
    "上海外滩茂悦大酒店",
    "国际港务大厦",
    "浦江饭店",
    "外滩茂悦大酒店",
    "上海白玉兰广场",
    "正大广场",
    "香格里拉酒店",
    "上海国金汇",
    "中银大厦",
    "交银金融大厦",
    "港务大厦",
    "中国保险大厦",
    "上海银行大厦",
    "黄金置地大厦",
    "时代金融中心",
    "恒生银行大厦",
    "中国民生银行大厦",
    "招商局大厦",
    "花旗集团大厦",
    "未来资产大厦",
    "中国平安金融大厦",
    "震旦国际大楼",
    "汇亚大厦",
    "上海凯宾斯基大酒店",
    "文华东方酒店",
    "上海外滩瑞吉酒店",
    "花旗银行大厦",
    "上海中粮海景壹号酒店公寓",
    "上海外汇交易中心",
    "中国银行大楼",
    "世茂皇家艾美酒店",
    "上海新世界丽笙大酒店",
    "上海大酒店",
    "上海威斯汀大饭店",
    "外滩18号",
    "外滩中心",
    "东方明珠广播电视塔",
    "中国金融信息中心",
}
UNSUITABLE = {
    "roof",
    "greenhouse",
    "hut",
    "shed",
    "corridor",
    "static_caravan",
    "canopy",
    "carport",
    "boathouse",
    "tent",
    "kiosk",
    "guardhouse",
    "ruins",
}
MAJOR = {
    "motorway": 7,
    "trunk": 6,
    "primary": 5,
    "secondary": 4,
    "tertiary": 3,
    "motorway_link": 3,
    "trunk_link": 3,
    "primary_link": 3,
    "secondary_link": 3,
    "residential": 2.1,
    "unclassified": 2.2,
}


def number(v):
    m = re.match(r"\s*(\d+(?:\.\d+)?)", v)
    return float(m.group(1)) if m else 0.0


def inside(objects, boundaries, predicate="within"):
    """Which objects fall within at least one boundary?"""
    flags = np.zeros(len(objects), bool)
    if len(boundaries):
        ids, _ = s.STRtree(boundaries).query(objects, predicate=predicate)
        flags[ids] = True
    return flags


def protected(o, t, hh, levels, z, k, n):
    hard = []
    with open("data/keepouts.csv", encoding="utf-8") as fp:
        for r in csv.DictReader(fp):
            pt = s.Point(xy([float(r["longitude"]), float(r["latitude"])]))
            hard.append(pt.buffer(float(r["radius_m"])))
    # The riverfront row is treated as a single ensemble, leaving infill streets behind it.
    hard.append(
        project(
            s.LineString(
                [(121.4851, 31.2444), (121.4842, 31.2416), (121.4856, 31.2378), (121.4887, 31.2338)]
            )
        ).buffer(62)
    )
    special = (
        np.array(
            [
                a["building"] in PROTECTED_TYPES
                or a.get("name", "") in RIVER_NAMES
                or bool(LANDMARKS.search(a.get("name", "")))
                or a.get("tourism") == "attraction"
                or a.get("historic") in ("memorial", "monument")
                or a.get("amenity") == "place_of_worship"
                for a in t
            ]
        )
        | (hh >= 180)
        | (levels >= 48)
    )
    # Adjacent historic parcels can be less than 3 m apart.
    gap = np.array([1.8 if a.get("amenity") == "place_of_worship" else 7.0 for a in t])
    hard.extend(s.buffer(o[special], gap[special], quad_segs=2))
    zone_names = [
        "环球港购物中心",
        "白玉兰广场",
        "豫园",
        "豫园商城",
        "恒隆广场",
        "国家会展中心（上海）",
        "外滩金融中心",
        "前滩太古里",
        "上海新国际博览中心",
        "徐家汇中心（在建）",
        "洛克·外滩源",
        "汤臣一品",
        "财富海景花园",
        "香格里拉",
        "明天广场",
    ]
    hard.extend(s.buffer(z[(k == "airport") | np.isin(n, zone_names)], 5, quad_segs=2))
    (ports,) = load("airports")
    hard.extend(p["airfield"] for p in ports.values())
    hard = np.asarray(hard)
    save("protected", hard)
    return hard, special


def imagery(c, w, d, angle):
    """Sample both seasons. Use the cleaner autumn pass for roof colour."""
    x, y = Transformer.from_crs(4326, 32651, always_xy=True).transform(*ll(c).T)
    ax, ay = np.cos(angle), np.sin(angle)
    length, width = w * 0.28, d * 0.26
    east = x[:, None] + np.stack([ax * 0, ax * length, -ax * length, -ay * width, ay * width], axis=1)
    north = y[:, None] + np.stack([ay * 0, ay * length, -ay * length, ax * width, -ax * width], axis=1)

    def read(scene, band):
        bands = 3 if band == "TCI" else 1
        data = np.empty((bands, *east.shape), np.uint8)
        pending = np.ones(len(east), dtype=bool)
        for folder in [CACHE, CACHE / "air"]:
            with rasterio.open(next(folder.glob(scene + "*" + band + ".tif"))) as src:
                cc, rr = (~src.transform) * (east, north)
                ok = pending & ((cc >= 0) & (cc < src.width) & (rr >= 0) & (rr < src.height)).all(axis=1)
                data[:, ok] = src.read()[:, rr[ok].astype(int), cc[ok].astype(int)]
                pending[ok] = False
        if pending.any():
            raise ValueError(f"{pending.sum()} structures beyond the available raster coverage")
        return data

    nov, aug = (read(scene, "SCL")[0] for scene in ("S2A", "S2B"))
    # Tile edge in the summer pass may be unobserved. Never discard on this alone.
    stale = (np.isin(nov, [4, 6]).sum(axis=1) >= 4) & (np.isin(aug, [4, 6]).sum(axis=1) >= 3)
    colors = []
    for scene in ("S2A", "S2B"):
        rgb = read(scene, "TCI").astype(float)
        color = np.median(rgb, axis=2)
        colors.append(color)
    r, g, b = colors[0]
    r2, g2, b2 = colors[1]
    # A rough chromatic cue only. Shadows and mixed pixels fall back to local style.
    red = (r > g * 1.105) & (r > 55) & ((r2 > g2 * 1.03) | (r2 == 0)) & (r > b * 1.15)
    blue = (b > r * 1.16) & (b > 60) & (b2 >= r2)
    return stale, red, blue


def resolve():
    (ring,) = load("coverage")
    z, k, n = load("zones")
    roads, rk = load("roads")
    o, t, oid = load("osm")
    g, h = load("sat")
    stats = {
        "osm_polygons": len(o),
        "remote_polygons": len(g),
        "s20_km2": round(load("ring")[0].area / 1e6, 3),
        "coverage_envelope_km2": round(ring.area / 1e6, 3),
    }
    hh = np.array([number(a.get("height", "")) for a in t])
    levels = np.array([number(a.get("building:levels", "")) for a in t])
    # Keep obvious typing errors from inadvertently clearing a large site.
    levels[levels > 150] = 0
    hh[hh > 650] = 0
    hard, special = protected(o, t, hh, levels, z, k, n)
    print("Protected zones", len(hard), flush=True)
    oa, ga = s.area(o), s.area(g)
    osm_keep = ~special & (oa >= 45) & np.array([a["building"] not in UNSUITABLE for a in t])
    # A very large unnamed envelope sometimes represents the whole compound.
    big = np.flatnonzero((oa > 9500) & osm_keep)
    ig, io = s.STRtree(o[big]).query(s.centroid(g[ga > 215]), predicate="within")
    broad = big[np.bincount(io, minlength=len(big)) >= 7]
    osm_keep[broad] = False
    o, t, oid, hh, levels, oa = [x[osm_keep] for x in (o, t, oid, hh, levels, oa)]
    ga_ok = (ga >= 48) & np.isfinite(h)
    g, h, ga, gid = g[ga_ok], h[ga_ok], ga[ga_ok], np.flatnonzero(ga_ok)
    # Match by actual overlap, not a shared city block or the nearest tower.
    v, u = s.STRtree(o).query(g, predicate="intersects")
    overlap = s.area(s.intersection(g[v], o[u]))
    match = overlap / np.sqrt(ga[v] * oa[u])
    order = np.argsort(-match, kind="stable")
    ju, best_i = np.unique(u[order], return_index=True)
    sel = order[best_i]
    oh = np.zeros(len(o))
    reliable = match[sel] > 0.18
    oh[ju[reliable]] = h[v[sel[reliable]]]
    # Small remnants close to a mapped building tend to be stairwells or duplicate roofs.
    dup = np.bincount(v, weights=overlap, minlength=len(g)) > ga * 0.145
    dup |= inside(s.centroid(g), s.buffer(o, 2.8, quad_segs=1))
    stats["satellite_overlaps_removed"] = int(dup.sum())
    mosaic = np.concatenate((o, g[~dup]))
    ids = np.concatenate((oid, -1 - gid[~dup]))
    alt = np.concatenate((oh, h[~dup]))
    a = np.concatenate((oa, ga[~dup]))
    print("Merged", len(mosaic), stats, flush=True)
    centers = s.centroid(mosaic)
    blocked = ~s.within(centers, ring) | inside(centers, hard)
    forbidden = z[
        np.isin(
            k,
            [
                "water",
                "basin",
                "pitch",
                "railway",
                "cemetery",
                "parking",
                "construction",
                "grass",
                "forest",
            ],
        )
    ]
    blocked |= inside(centers, forbidden) & (ids < 0)
    blocked |= inside(centers, z[np.isin(k, ["water", "basin", "pitch"])])
    park = inside(centers, z[k == "park"])
    blocked |= park & (ids < 0) & (a < 450)
    blocked |= inside(centers, s.buffer(roads, np.array([MAJOR[q] for q in rk]), quad_segs=1))
    valid = ~blocked
    mosaic, ids, alt, a = [q[valid] for q in (mosaic, ids, alt, a)]
    c, w, d, angle = rectangles(mosaic)
    stale, red, blue = imagery(c, w, d, angle)
    stats["two_season_green_water_rejected"] = int((stale & (ids < 0)).sum())
    valid = (~stale | (ids > 0)) & (d >= 4.2) & (w / d < 16) & (a >= (ids < 0) * 22 + 46) & (w < 550)
    mosaic, ids, alt, a, c, w, d, angle, red, blue = [
        q[valid] for q in (mosaic, ids, alt, a, c, w, d, angle, red, blue)
    ]
    print("After masks", len(mosaic), "red", red.sum(), "blue", blue.sum(), flush=True)
    tags = t[(~blocked)[: len(o)]][valid[: np.sum(~blocked[: len(o)])]]
    assert len(tags) == (ids > 0).sum()
    level = np.zeros(len(ids))
    height = np.zeros(len(ids))
    level[: len(tags)] = levels[(~blocked)[: len(o)]][valid[: np.sum(~blocked[: len(o)])]]
    height[: len(tags)] = hh[(~blocked)[: len(o)]][valid[: np.sum(~blocked[: len(o)])]]
    # Geographic context is used only as a fallback for unknown uses.
    context = np.full(len(ids), "", dtype="<U13")
    district = np.zeros(len(ids), int)
    for kind in ["industrial", "commercial", "retail", "residential", "campus"]:
        ix = np.flatnonzero(k == kind)
        ii, jj = s.STRtree(z[ix]).query(s.points(c), predicate="within")
        context[ii] = kind
        district[ii] = ix[jj] + 1
    stats["matched_satellite_heights"] = int(((ids > 0) & (alt > 0)).sum())
    stats["post_mask_candidates"] = len(mosaic)
    save(
        "candidates",
        mosaic,
        ids,
        alt,
        a,
        c,
        w,
        d,
        angle,
        red,
        blue,
        tags,
        level,
        height,
        context,
        district,
        stats,
    )


if __name__ == "__main__":
    resolve()
