"""Build a local cache from the dated OSM and Che et al. extracts."""

import pickle
import zipfile
from pathlib import Path

import numpy as np
import osmium
import shapefile
import shapely as s

from .geo import BBOX, project
from .regions import air_areas

CACHE = Path("cache")


def save(name, *objects):
    with (CACHE / (name + ".pickle")).open("wb") as fp:
        pickle.dump(objects, fp, protocol=5)


def load(name):
    with (CACHE / (name + ".pickle")).open("rb") as fp:
        return pickle.load(fp)


class Shanghai(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.factory = osmium.geom.WKBFactory()
        self.ring, self.road, self.zones, self.buildings = [], [], [], []
        self.airfields, self.runways = {}, []
        self.pois = []
        self.errors = 0

    def node(self, n):
        if (
            "name" in n.tags
            and n.location.valid()
            and BBOX[0] < n.lon < BBOX[2]
            and BBOX[1] < n.lat < BBOX[3]
        ):
            self.pois.append((n.lon, n.lat, n.tags["name"]))

    def way(self, w):
        if w.tags.get("aeroway") == "runway":
            try:
                self.runways.append(s.from_wkb(self.factory.create_linestring(w)))
            except (RuntimeError, osmium.InvalidLocationError):
                self.errors += 1
            return
        hw = w.tags.get("highway")
        if hw not in (
            "motorway",
            "trunk",
            "primary",
            "secondary",
            "tertiary",
            "motorway_link",
            "trunk_link",
            "residential",
            "unclassified",
            "primary_link",
            "secondary_link",
        ):
            return
        if "tunnel" in w.tags and hw != "motorway":
            return
        try:
            line = s.from_wkb(self.factory.create_linestring(w))
        except (RuntimeError, osmium.InvalidLocationError):
            return
        if hw == "motorway" and "S20" in w.tags.get("ref", "").split(";"):
            self.ring.append(line)
        if w.tags.get("tunnel") != "yes" and w.tags.get("bridge") != "yes":
            self.road.append((line, hw))

    def area(self, a):
        t = a.tags
        build = t.get("building")
        land = t.get("landuse")
        if not build and not (
            land
            or t.get("natural") == "water"
            or t.get("waterway") == "riverbank"
            or t.get("leisure")
            or t.get("aeroway")
            or t.get("amenity")
            or t.get("construction")
            or t.get("demolished:building")
        ):
            return
        try:
            g = s.from_wkb(self.factory.create_multipolygon(a))
        except (RuntimeError, osmium.InvalidLocationError, s.errors.GEOSException):
            self.errors += 1
            return
        if not bbox_hit(g.bounds):
            return
        if t.get("aeroway") == "aerodrome" and t.get("icao") in ("ZSSS", "ZSPD"):
            self.airfields[t.get("icao")] = g
        if build and build not in ("no", "construction", "ruins", "destroyed", "demolished"):
            if t.get("location") == "underground" or t.get("layer", "0").startswith("-"):
                return
            self.buildings.append((g, dict(t), a.id))
        else:
            if t.get("natural") == "water" or t.get("waterway") == "riverbank":
                kind = "water"
            elif t.get("aeroway") in ("aerodrome", "apron", "runway", "helipad", "taxiway"):
                kind = "airport"
            elif t.get("leisure") in ("pitch", "track", "golf_course", "swimming_pool"):
                kind = "pitch"
            elif t.get("leisure") in ("park", "garden"):
                kind = "park"
            elif t.get("amenity") in ("school", "college", "university", "kindergarten", "hospital"):
                kind = "campus"
            elif (
                t.get("demolished:building")
                or build == "construction"
                or land in ("construction", "brownfield")
            ):
                kind = "construction"
            elif t.get("amenity") == "parking" and t.get("parking") not in ("underground", "multi-storey"):
                kind = "parking"
            elif land in (
                "residential",
                "industrial",
                "commercial",
                "retail",
                "railway",
                "cemetery",
                "grass",
                "forest",
                "basin",
            ):
                kind = land
            else:
                return
            self.zones.append((g, kind, t.get("name", "")))


def bbox_hit(b):
    return b[2] >= BBOX[0] and b[3] >= BBOX[1] and b[0] <= BBOX[2] and b[1] <= BBOX[3]


def explode(geoms, fields, ring):
    base = project(np.asarray(geoms))
    bad = ~s.is_valid(base)
    base[bad] = s.make_valid(base[bad])
    polys, ids = s.get_parts(base, return_index=True)
    keep = (s.get_type_id(polys) == 3) & (s.area(polys) > 1) & s.intersects(ring, polys)
    return polys[keep], *[np.asarray(field)[ids[keep]] for field in fields]


def osm():
    h = Shanghai()
    h.apply_file(str(CACHE / "shanghai.osm.pbf"), locations=True)
    ring = project(max(s.get_parts(s.polygonize(h.ring)), key=s.area))
    assert ring.is_valid and 630e6 < ring.area < 700e6
    print("S20", round(ring.area / 1e6, 2), "km²", len(h.ring), "ways", h.errors, "OSM errors", flush=True)
    save("ring", ring)
    ports = air_areas(h.airfields, h.runways)
    save("airports", ports)
    ring = s.union_all([ring, *[r["zone"] for r in ports.values()]])
    save("coverage", ring)
    s.prepare(ring)
    roads, types = map(np.asarray, zip(*h.road))
    roads = project(roads)
    keep = s.intersects(ring, roads)
    save("roads", roads[keep], types[keep])
    save("pois", h.pois)
    for name, raw in [("zones", h.zones), ("osm", h.buildings)]:
        geoms, *fields = zip(*raw)
        rows = explode(geoms, fields, ring)
        print(name, len(rows[0]), flush=True)
        save(name, *rows)


def satellite():
    (ring,) = load("coverage")
    s.prepare(ring)
    rows, heights, sections, values = [], [], [], []

    def flush():
        if rows:
            local, h = explode(rows, [heights], ring)
            sections.append(local)
            values.append(h)
            rows.clear()
            heights.clear()

    for tile in ["2433", "2435"]:
        with zipfile.ZipFile(CACHE / (tile + ".zip")) as z:
            for name in z.namelist():
                if name.endswith((".shp", ".dbf", ".shx")) and not (CACHE / name).exists():
                    z.extract(name, CACHE)
        with shapefile.Reader(next(CACHE.glob(tile + "_*.shp"))) as reader:
            for rec in reader.iterShapeRecords(bbox=BBOX, fields=["Height"]):
                shp = rec.shape
                if not shp.points:
                    continue
                if len(shp.parts) == 1:
                    rows.append(s.Polygon(shp.points))
                else:
                    rows.append(s.geometry.shape(shp.__geo_interface__))
                heights.append(rec.record[0])
                if len(rows) >= 30000:
                    flush()
        flush()
        print(tile, sum(map(len, sections)), flush=True)
    polygons, h = np.concatenate(sections), np.concatenate(values)
    print("3D-GloBFP", len(h), np.percentile(h, [0, 10, 25, 50, 75, 90, 95, 99, 100]))
    save("sat", polygons, h)


if __name__ == "__main__":
    osm()
    satellite()
