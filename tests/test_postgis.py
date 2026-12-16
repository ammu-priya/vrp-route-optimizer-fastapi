"""PostGIS integration tests. They run only when DATABASE_URL is set,
for example through `docker compose run --rm api pytest`."""

import os

import pytest
from fastapi.testclient import TestClient

from app.main import app

pytestmark = pytest.mark.skipif(
    not os.getenv("DATABASE_URL"),
    reason="DATABASE_URL not set; run inside docker compose to exercise PostGIS",
)

KORAMANGALA = {"lat": 12.9352, "lng": 77.6245}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_seed_is_idempotent(client):
    first = client.post("/api/v1/stops/seed").json()["inserted"]
    second = client.post("/api/v1/stops/seed").json()["inserted"]
    assert first >= 0
    assert second == 0


def test_nearby_returns_stops_sorted_by_distance(client):
    client.post("/api/v1/stops/seed")
    response = client.get(
        "/api/v1/stops/nearby",
        params={**KORAMANGALA, "radius_m": 10_000, "limit": 50},
    )
    assert response.status_code == 200
    stops = response.json()

    assert len(stops) > 0
    distances = [s["distance_m"] for s in stops]
    assert distances == sorted(distances)
    assert all(d <= 10_000 for d in distances)


def test_nearby_respects_radius_and_limit(client):
    client.post("/api/v1/stops/seed")
    tiny = client.get(
        "/api/v1/stops/nearby", params={**KORAMANGALA, "radius_m": 1, "limit": 50}
    ).json()
    assert tiny == []

    limited = client.get(
        "/api/v1/stops/nearby", params={**KORAMANGALA, "radius_m": 50_000, "limit": 2}
    ).json()
    assert len(limited) == 2
