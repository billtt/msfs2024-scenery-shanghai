"""Airport neighbourhoods derived from mapped runway ends, in local metres."""

import numpy as np
import shapely as s

from .geo import ll, project

# The area between the mapped aprons includes terminals and service lands
# which are deliberately left to simulator or add-on airports. Extend protection
# to the rail interchange and the works at Pudong's south terminal.
INTERCHANGES = {
    "ZSSS": [
        (121.31242, 31.1927),
        (121.3220, 31.1931),
        (121.3220, 31.1993),
        (121.31237, 31.1987),
    ],
    "ZSPD": [
        (121.7954, 31.1151),
        (121.7994, 31.1047),
        (121.8515, 31.1071),
        (121.8527, 31.1188),
    ],
}
NORTH_BUND = project(s.box(121.4868, 31.2489, 121.5142, 31.2602))


def air_areas(airfields, runways):
    """Use all seven runway axes. These are scenery bounds, not flight procedures."""
    axes = project(np.asarray(runways))
    result = {}
    for key in INTERCHANGES:
        air = project(airfields[key])
        active = air.convex_hull.buffer(35).union(project(s.Polygon(INTERCHANGES[key])).buffer(8))
        nearby = axes[s.dwithin(axes, air, 60) & (s.length(axes) > 2100)]
        ends = np.array([s.get_coordinates(line)[[0, -1]] for line in nearby])
        if len(ends) != (2 if key == "ZSSS" else 5):
            raise ValueError(f"Unexpected runway coverage for {key}")
        fans = []
        inner = []
        for a, b in ends:
            for th, other in ((a, b), (b, a)):
                e = (th - other) / np.linalg.norm(th - other)
                t = np.array([-e[1], e[0]])
                p = th + e * 9000
                fans.append(s.Polygon([th - t * 1280, th + t * 1280, p + t * 3100, p - t * 3100]))
                inner.append(s.LineString([th, p]))
        sectors = s.union_all(fans).buffer(1).simplify(4)
        zone = air.convex_hull.buffer(4500, quad_segs=16).union(sectors).simplify(3)
        result[key] = {"zone": zone, "airfield": active, "ends": ends, "axes": s.MultiLineString(inner)}
        print(
            key,
            len(ends),
            "runways",
            round(zone.area / 1e6, 2),
            "km²",
            ll(np.reshape(zone.bounds, (2, 2))).round(5).tolist(),
            flush=True,
        )
    return result
