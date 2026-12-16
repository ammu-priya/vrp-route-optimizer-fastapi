"""HTTP API. Interactive docs are served at /docs (Swagger UI) and /redoc."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Query

from app import __version__, db
from app.config import get_settings
from app.geo import distance_matrix_m
from app.sample_data import SAMPLE_CAPACITY, SAMPLE_DEPOT, SAMPLE_STOPS, SAMPLE_VEHICLES
from app.schemas import (
    DistanceMatrixRequest,
    DistanceMatrixResponse,
    NearbyStop,
    OptimizeRequest,
    OptimizeResponse,
    RouteOut,
    SeedResponse,
)
from app.solver import SolverError, solve_vrp

app = FastAPI(
    title="VRP Route Optimizer",
    version=__version__,
    description=(
        "Geospatial delivery-route optimisation. Capacitated VRP solved with "
        "Google OR-Tools; stops are stored and queried in PostGIS."
    ),
)


def _require_database_url() -> str:
    url = get_settings().database_url
    if not url:
        raise HTTPException(status_code=503, detail="DATABASE_URL is not configured")
    return url


@app.get("/health", tags=["meta"])
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@app.post("/api/v1/distance-matrix", response_model=DistanceMatrixResponse, tags=["routing"])
def distance_matrix(payload: DistanceMatrixRequest) -> DistanceMatrixResponse:
    points = [(p.lat, p.lng) for p in payload.points]
    return DistanceMatrixResponse(matrix=distance_matrix_m(points))


@app.post("/api/v1/routes/optimize", response_model=OptimizeResponse, tags=["routing"])
def optimize_routes(payload: OptimizeRequest) -> OptimizeResponse:
    settings = get_settings()
    points = [(payload.depot.lat, payload.depot.lng)] + [(s.lat, s.lng) for s in payload.stops]
    demands = [0] + [s.demand for s in payload.stops]
    matrix = distance_matrix_m(points)

    try:
        result = solve_vrp(
            matrix,
            demands,
            vehicles=payload.vehicles,
            capacity=payload.vehicle_capacity,
            time_limit_s=settings.solver_time_limit_s,
            unassigned_penalty=settings.unassigned_penalty,
        )
    except SolverError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    # Matrix index n maps to payload.stops[n - 1] (index 0 is the depot).
    ids = [s.id for s in payload.stops]
    routes = [
        RouteOut(
            vehicle=r.vehicle,
            stop_ids=[ids[n - 1] for n in r.nodes],
            load=r.load,
            distance_m=r.distance_m,
        )
        for r in result.routes
    ]
    return OptimizeResponse(
        total_distance_m=sum(r.distance_m for r in routes),
        routes=routes,
        unassigned_stop_ids=[ids[n - 1] for n in result.unassigned],
    )


@app.get("/api/v1/sample-request", response_model=OptimizeRequest, tags=["routing"])
def sample_request() -> OptimizeRequest:
    """A ready-to-send Bengaluru example for POST /api/v1/routes/optimize."""
    return OptimizeRequest(
        depot=SAMPLE_DEPOT,
        stops=SAMPLE_STOPS,
        vehicles=SAMPLE_VEHICLES,
        vehicle_capacity=SAMPLE_CAPACITY,
    )


@app.post("/api/v1/stops/seed", response_model=SeedResponse, tags=["stops"])
def seed_stops() -> SeedResponse:
    inserted = db.seed_sample_stops(_require_database_url())
    return SeedResponse(inserted=inserted)


@app.get("/api/v1/stops/nearby", response_model=list[NearbyStop], tags=["stops"])
def nearby(
    lat: float = Query(ge=-90, le=90),
    lng: float = Query(ge=-180, le=180),
    radius_m: float = Query(default=5000, gt=0, le=100_000),
    limit: int = Query(default=20, ge=1, le=200),
) -> list[NearbyStop]:
    """Stops within `radius_m` metres of a point, nearest first (PostGIS ST_DWithin)."""
    return db.nearby_stops(_require_database_url(), lat, lng, radius_m, limit)
