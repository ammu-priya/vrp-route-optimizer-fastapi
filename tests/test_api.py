import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _stop(stop_id, lat=12.97, lng=77.6, demand=1):
    return {"id": stop_id, "name": stop_id, "lat": lat, "lng": lng, "demand": demand}


DEPOT = {"name": "Hub", "lat": 12.9352, "lng": 77.6245}


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_swagger_docs_are_served():
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").json()["info"]["title"] == "VRP Route Optimizer"


def test_optimize_serves_every_stop_and_respects_capacity():
    payload = {
        "depot": DEPOT,
        "stops": [
            _stop("A", 12.9784, 77.6408, 2),
            _stop("B", 12.9698, 77.7500, 3),
            _stop("C", 12.9308, 77.5838, 1),
            _stop("D", 12.9116, 77.6474, 2),
        ],
        "vehicles": 2,
        "vehicle_capacity": 5,
    }
    body = client.post("/api/v1/routes/optimize", json=payload).json()

    served = sorted(sid for route in body["routes"] for sid in route["stop_ids"])
    assert served == ["A", "B", "C", "D"]
    assert body["unassigned_stop_ids"] == []
    assert all(route["load"] <= 5 for route in body["routes"])
    assert body["total_distance_m"] == sum(r["distance_m"] for r in body["routes"])


def test_optimize_reports_oversized_stop_as_unassigned():
    payload = {
        "depot": DEPOT,
        "stops": [_stop("small", demand=1), _stop("huge", 13.0, 77.6, demand=99)],
        "vehicles": 1,
        "vehicle_capacity": 10,
    }
    body = client.post("/api/v1/routes/optimize", json=payload).json()
    assert body["unassigned_stop_ids"] == ["huge"]


def test_sample_request_can_be_solved_end_to_end():
    sample = client.get("/api/v1/sample-request").json()
    response = client.post("/api/v1/routes/optimize", json=sample)

    assert response.status_code == 200
    body = response.json()
    served = [sid for route in body["routes"] for sid in route["stop_ids"]]
    # Every stop is either served exactly once or reported as unassigned.
    assert sorted(served + body["unassigned_stop_ids"]) == sorted(s["id"] for s in sample["stops"])
    assert len(served) == len(set(served))


def test_duplicate_stop_ids_are_rejected():
    payload = {
        "depot": DEPOT,
        "stops": [_stop("X"), _stop("X", 13.0)],
        "vehicles": 1,
        "vehicle_capacity": 10,
    }
    response = client.post("/api/v1/routes/optimize", json=payload)
    assert response.status_code == 422
    assert "duplicate stop ids" in response.text


@pytest.mark.parametrize("bad_lat", [91, -91])
def test_latitude_out_of_range_is_rejected(bad_lat):
    payload = {
        "depot": {"lat": bad_lat, "lng": 77.6},
        "stops": [_stop("A")],
        "vehicles": 1,
        "vehicle_capacity": 10,
    }
    assert client.post("/api/v1/routes/optimize", json=payload).status_code == 422


def test_distance_matrix_endpoint_returns_square_matrix():
    points = [{"lat": 12.9352, "lng": 77.6245}, {"lat": 12.9784, "lng": 77.6408}]
    body = client.post("/api/v1/distance-matrix", json={"points": points}).json()

    assert body["unit"] == "meters"
    assert len(body["matrix"]) == 2
    assert body["matrix"][0][0] == 0 and body["matrix"][0][1] == body["matrix"][1][0]


def test_nearby_requires_database_configuration(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    response = client.get("/api/v1/stops/nearby", params={"lat": 12.9, "lng": 77.6})
    assert response.status_code == 503
