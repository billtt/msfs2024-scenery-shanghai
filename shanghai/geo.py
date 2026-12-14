"""Local east and north in metres. Geographic inputs are always WGS 84."""

import numpy as np
import shapely as s

ORIGIN = np.array([121.49, 31.25])
# Radii of curvature at 31.25 N. Rectangular axes preserve true north.
SCALE = np.array([95253.9, 110873.8])
BBOX = (121.265, 31.03, 121.914, 31.39)


def xy(points):
    return (np.asarray(points) - ORIGIN) * SCALE


def ll(points):
    return np.asarray(points) / SCALE + ORIGIN


def project(g):
    return s.transform(g, xy)


def rectangles(geoms):
    """Envelope axes. Angle is CCW from east. Width is the longer dimension."""
    # GEOS may examine collinear candidate edges. Validate the result itself.
    with np.errstate(invalid="ignore", divide="ignore"):
        rect = s.oriented_envelope(geoms)
    if not np.all(s.is_valid(rect) & (s.area(rect) > 0)):
        raise ValueError("Non-polygon building envelope")
    corners = s.get_coordinates(rect).reshape(-1, 5, 2)
    center = (corners[:, 0] + corners[:, 2]) * 0.5
    edges = np.diff(corners[:, :3], axis=1)
    dims = np.linalg.norm(edges, axis=2)
    large = np.argmax(dims, axis=1)
    e = edges[np.arange(len(geoms)), large]
    angle = (np.arctan2(e[:, 1], e[:, 0]) + np.pi / 2) % np.pi - np.pi / 2
    return center, dims.max(1), dims.min(1), angle
