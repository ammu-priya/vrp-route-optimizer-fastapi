"""Geodesic distance helpers.

Distances are straight-line (great-circle) metres. Road-network distances
would need a routing engine such as OSRM or Valhalla; see the README.
"""

from __future__ import annotations

from math import asin, cos, radians, sin, sqrt
from typing import Sequence

EARTH_RADIUS_M = 6_371_008.8  # IUGG mean Earth radius


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in metres between two WGS-84 points."""
    phi1, phi2 = radians(lat1), radians(lat2)
    d_phi = radians(lat2 - lat1)
    d_lambda = radians(lng2 - lng1)
    a = sin(d_phi / 2) ** 2 + cos(phi1) * cos(phi2) * sin(d_lambda / 2) ** 2
    # min() guards against floating-point values marginally above 1.0.
    return 2 * EARTH_RADIUS_M * asin(min(1.0, sqrt(a)))


def distance_matrix_m(points: Sequence[tuple[float, float]]) -> list[list[int]]:
    """Symmetric integer distance matrix (metres) for (lat, lng) points.

    OR-Tools requires integer costs, so distances are rounded to whole metres.
    """
    n = len(points)
    matrix = [[0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            d = round(haversine_m(*points[i], *points[j]))
            matrix[i][j] = d
            matrix[j][i] = d
    return matrix
