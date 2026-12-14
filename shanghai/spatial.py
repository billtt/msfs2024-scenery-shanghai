"""Check the projected extents of *actual exported meshes* for all three LODs.
Only placements close to the boundary or a keepout need the narrow-phase test.
"""

import json
from pathlib import Path

import numpy as np
import shapely as s

from .sdk import DATA, LIB, read


def load_positions(folder, key):
    vertices = []
    tris = []
    count = 0
    for i in range(3):
        if folder is None:
            from .buildings import generate

            v, t = generate(key, i)
            vertices.append(v[:, [0, 2]] * [1, -1])
            tris.append(t.astype(int) + count)
            count += len(v)
            continue
        path = folder / "PackageSources" / LIB / key / (key + f"_LOD{i:02}.gltf")
        gltf = json.loads(path.read_bytes())
        buf = (path.parent / gltf["buffers"][0]["uri"]).read_bytes()
        n = gltf["accessors"][0]["count"]
        v = np.frombuffer(buf, dtype="<f4", count=n * 8).reshape(-1, 8)[:, [0, 2]] * [1, -1]
        t = np.frombuffer(
            buf,
            dtype="<u2",
            offset=gltf["bufferViews"][1]["byteOffset"],
            count=gltf["accessors"][3]["count"],
        )
        vertices.append(v)
        tris.append(t.astype(int).reshape(-1, 3) + count)
        count += n
    return np.concatenate(vertices), np.concatenate(tris)


def worldspace(folder, models, c, theta, scale, refs, ring, hard):
    tr = s.STRtree(hard)
    limits = np.array([max(m["dims"][:2]) * 1.2 + 6 for m in models])[refs] * scale
    boxes = s.box(c[:, 0] - limits, c[:, 1] - limits, c[:, 0] + limits, c[:, 1] + limits)
    candidates = np.unique(
        np.concatenate([tr.query(boxes, predicate="intersects")[0], np.where(~s.contains(ring, boxes))[0]])
    )
    cache = {}
    bad = []
    for j in candidates:
        mi = refs[j]
        if mi not in cache:
            cache[mi] = load_positions(folder, models[mi]["key"] if folder else models[mi])
        v, t = cache[mi]
        co, si = np.cos(theta[j]), np.sin(theta[j])
        pt = (v @ np.array([[co, si], [-si, co]])) * scale[j] + c[j]
        hull = s.MultiPoint(pt).convex_hull
        near = tr.query(hull, predicate="intersects")
        if not len(near) and ring.contains(hull):
            continue
        pp = pt[t]
        # Include edge-on walls as line segments, as well as roofs and overhangs.
        aa = s.multipoints(pp)
        projected = s.convex_hull(aa)
        if tr.query(projected, predicate="intersects").size or not s.within(projected, ring).all():
            bad.append(j)
    return np.array(bad, int)


if __name__ == "__main__":
    import sys

    data = read("boundary.json.gz")
    rows = dict(np.load(DATA / "sites.npz"))
    models = read("models.json.gz")
    ix = worldspace(
        Path(sys.argv[1]),
        models,
        rows["center"],
        rows["angle"].astype(float),
        rows["scale"],
        rows["model"],
        s.from_geojson(data["coverage"]),
        s.from_geojson(data["protected"]),
    )
    print("Clashes", len(ix))
    for j in ix[:25]:
        print(j, rows["ids"][j], models[rows["model"][j]]["key"], rows["center"][j])
