# VRP Route Optimizer (FastAPI + OR-Tools + PostGIS)

A small geospatial microservice that assigns delivery stops to a fleet of
capacity-limited vehicles and orders each vehicle's route to keep total
distance low. It uses **Google OR-Tools** for the Capacitated Vehicle Routing
Problem (CVRP), **FastAPI** with **Pydantic** for the HTTP layer, and
**PostGIS** to store stops and run spatial queries.

Sample data uses approximate Bengaluru neighbourhood coordinates.

## Features

- `POST /api/v1/routes/optimize`: capacitated VRP with per-stop demand, a fleet size, and a vehicle capacity.
- Unserved stops are reported in `unassigned_stop_ids` rather than failing the request.
- `POST /api/v1/distance-matrix`: pairwise great-circle distances in metres.
- `POST /api/v1/stops/seed` and `GET /api/v1/stops/nearby`: PostGIS-backed stop storage and `ST_DWithin` radius search.
- Swagger UI at `/docs`, OpenAPI at `/openapi.json`.
- Strict input validation: coordinate ranges, unique stop IDs, size limits.
- `pytest` suite. It runs without a database, and PostGIS tests run automatically inside Docker Compose.

## Architecture

```mermaid
flowchart LR
    Client["Client / dispatcher UI"] -->|JSON| API["FastAPI app<br/>app/main.py"]
    API --> Val["Pydantic schemas<br/>validation"]
    API --> Geo["geo.py<br/>haversine distance matrix"]
    Geo --> Solver["solver.py<br/>OR-Tools CVRP<br/>capacity + disjunctions"]
    API -->|"DATABASE_URL"| DB["db.py<br/>psycopg"]
    DB --> PG[("PostGIS<br/>delivery_stops<br/>GEOGRAPHY(POINT,4326)<br/>GiST index")]
    Solver -->|"routes + unassigned"| API
```

Request flow for `/routes/optimize`:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as FastAPI
    participant G as geo.distance_matrix_m
    participant S as OR-Tools solver
    C->>A: POST /api/v1/routes/optimize
    A->>A: validate (ranges, unique ids)
    A->>G: depot + stops -> integer metre matrix
    G-->>A: n x n matrix
    A->>S: matrix, demands, vehicles, capacity
    S->>S: PATH_CHEAPEST_ARC, then guided local search
    S-->>A: routes, dropped nodes
    A-->>C: 200 OK with routes and unassigned_stop_ids
```

## Project layout

```
app/
  main.py         HTTP routes
  schemas.py      Pydantic request and response models
  solver.py       OR-Tools CVRP model (no web dependencies, easy to unit test)
  geo.py          haversine distance and matrix
  db.py           PostGIS schema, seeding, nearby query
  sample_data.py  Bengaluru sample depot and stops
  config.py       environment-driven settings
tests/            pytest suite
docker-compose.yml  api + postgis/postgis:16-3.4
```

## Quick start

### With Docker (recommended, includes PostGIS)

```bash
cp .env.example .env          # then set POSTGRES_PASSWORD
docker compose up --build
```

- API docs: http://localhost:8000/docs
- Seed the sample stops: `curl -X POST http://localhost:8000/api/v1/stops/seed`
- Run the full test suite, including PostGIS tests: `docker compose run --rm api pytest`

### Local (no database)

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest
uvicorn app.main:app --reload
```

PostGIS tests are skipped unless `DATABASE_URL` is set.

## API examples

### Optimise routes

```bash
curl -s -X POST http://localhost:8000/api/v1/routes/optimize \
  -H "Content-Type: application/json" \
  -d '{
        "depot": {"name": "Koramangala hub", "lat": 12.9352, "lng": 77.6245},
        "stops": [
          {"id": "S1", "name": "Indiranagar",  "lat": 12.9784, "lng": 77.6408, "demand": 2},
          {"id": "S2", "name": "Whitefield",   "lat": 12.9698, "lng": 77.7500, "demand": 3},
          {"id": "S3", "name": "Jayanagar",    "lat": 12.9308, "lng": 77.5838, "demand": 1}
        ],
        "vehicles": 2,
        "vehicle_capacity": 5
      }'
```

Or call `GET /api/v1/sample-request` to get the full 10-stop Bengaluru request.

Example response for the full sample request (`vehicles: 3`, `vehicle_capacity: 10`).
Routes can differ slightly between runs because the solver has a time budget:

```json
{
  "total_distance_m": 98737,
  "routes": [
    {"vehicle": 0, "stop_ids": ["S1", "S7", "S10", "S6"], "load": 10, "distance_m": 41659},
    {"vehicle": 1, "stop_ids": ["S2", "S9"],              "load": 5,  "distance_m": 28292},
    {"vehicle": 2, "stop_ids": ["S3", "S8", "S5", "S4"],  "load": 8,  "distance_m": 28786}
  ],
  "unassigned_stop_ids": []
}
```

Every stop appears once. No route exceeds `vehicle_capacity`. Distances are
straight-line totals, including the return leg to the depot.

### Validation error

Duplicate stop IDs or out-of-range coordinates return `422` with Pydantic details:

```bash
curl -s -X POST http://localhost:8000/api/v1/routes/optimize \
  -H "Content-Type: application/json" \
  -d '{"depot":{"lat":95,"lng":77.6},"stops":[{"id":"A","lat":12.9,"lng":77.6}],"vehicles":1,"vehicle_capacity":10}'
```

### Distance matrix

```bash
curl -s -X POST http://localhost:8000/api/v1/distance-matrix \
  -H "Content-Type: application/json" \
  -d '{"points":[{"lat":12.9352,"lng":77.6245},{"lat":12.9784,"lng":77.6408}]}'
```

```json
{"unit": "meters", "matrix": [[0, 5118], [5118, 0]]}
```

### PostGIS nearby search

```bash
curl -s "http://localhost:8000/api/v1/stops/nearby?lat=12.9352&lng=77.6245&radius_m=5000&limit=5"
```

## Design decisions

- **Integer costs.** OR-Tools works on integers, so distances are rounded to whole metres.
- **Dropped stops, not hard failure.** Each stop has a disjunction with a large penalty (`UNASSIGNED_PENALTY`). If a stop cannot fit any vehicle, the response still contains the other routes and lists the dropped stop.
- **Capacity as a dimension.** Vehicle capacity is an OR-Tools `Dimension`, so the solver enforces it during search.
- **Search strategy.** `PATH_CHEAPEST_ARC` builds the first solution. `GUIDED_LOCAL_SEARCH` improves it within `SOLVER_TIME_LIMIT_S`.
- **Geography, not geometry.** PostGIS stores points as `GEOGRAPHY`, so `ST_DWithin` and `ST_Distance` return metres on the spheroid, and a GiST index serves radius queries.
- **Pure core.** `solver.py` and `geo.py` have no FastAPI or database imports, so they are tested directly.

## Limitations

- Distances are straight-line (haversine). Road distance needs a routing engine such as OSRM or Valhalla, which can replace `distance_matrix_m` behind the same interface.
- The solver is a heuristic. It returns good routes within the time budget, not a proven optimum.
- No authentication. Put it behind an API gateway before exposing it.
- Single-depot, homogeneous fleet. Time windows and multi-depot are not modelled.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | unset | PostGIS connection string. Stop endpoints return 503 without it. |
| `SOLVER_TIME_LIMIT_S` | `5` | Search time budget per request. |
| `UNASSIGNED_PENALTY` | `100000000` | Cost of dropping a stop, in metres. |
| `POSTGRES_*` | see `.env.example` | Used by Docker Compose only. |
