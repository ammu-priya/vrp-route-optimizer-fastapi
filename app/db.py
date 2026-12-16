"""PostGIS persistence and spatial queries.

Stops are stored as ``GEOGRAPHY(POINT, 4326)`` so that ``ST_DWithin`` and
``ST_Distance`` work in metres on the spheroid, with a GiST index for speed.
"""

from __future__ import annotations

import psycopg
from psycopg.rows import dict_row

from app.sample_data import SAMPLE_STOPS
from app.schemas import NearbyStop

SCHEMA_STATEMENTS: tuple[str, ...] = (
    "CREATE EXTENSION IF NOT EXISTS postgis",
    """
    CREATE TABLE IF NOT EXISTS delivery_stops (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        demand INTEGER NOT NULL CHECK (demand >= 0),
        location GEOGRAPHY(POINT, 4326) NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS delivery_stops_location_idx "
    "ON delivery_stops USING GIST (location)",
)

NEARBY_SQL = """
    WITH origin AS (
        SELECT ST_SetSRID(ST_MakePoint(%(lng)s, %(lat)s), 4326)::geography AS g
    )
    SELECT
        s.id,
        s.name,
        ST_Y(s.location::geometry) AS lat,
        ST_X(s.location::geometry) AS lng,
        ROUND(ST_Distance(s.location, origin.g))::int AS distance_m
    FROM delivery_stops AS s, origin
    WHERE ST_DWithin(s.location, origin.g, %(radius_m)s)
    ORDER BY distance_m, s.id
    LIMIT %(limit)s
"""


def _connect(database_url: str) -> psycopg.Connection:
    return psycopg.connect(database_url, row_factory=dict_row)


def ensure_schema(database_url: str) -> None:
    with _connect(database_url) as conn:
        for statement in SCHEMA_STATEMENTS:
            conn.execute(statement)


def seed_sample_stops(database_url: str) -> int:
    """Insert the sample stops. Existing ids are left untouched. Returns rows inserted."""
    ensure_schema(database_url)
    inserted = 0
    with _connect(database_url) as conn:
        for stop in SAMPLE_STOPS:
            cur = conn.execute(
                """
                INSERT INTO delivery_stops (id, name, demand, location)
                VALUES (%s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography)
                ON CONFLICT (id) DO NOTHING
                """,
                (stop.id, stop.name, stop.demand, stop.lng, stop.lat),
            )
            inserted += cur.rowcount
    return inserted


def nearby_stops(
    database_url: str, lat: float, lng: float, radius_m: float, limit: int
) -> list[NearbyStop]:
    with _connect(database_url) as conn:
        rows = conn.execute(
            NEARBY_SQL,
            {"lat": lat, "lng": lng, "radius_m": radius_m, "limit": limit},
        ).fetchall()
    return [NearbyStop(**row) for row in rows]
