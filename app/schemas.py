"""Pydantic request and response models."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field, model_validator

Lat = Annotated[float, Field(ge=-90, le=90, description="Latitude in degrees")]
Lng = Annotated[float, Field(ge=-180, le=180, description="Longitude in degrees")]


class Point(BaseModel):
    lat: Lat
    lng: Lng


class Depot(Point):
    name: str = Field(default="Depot", max_length=120)


class Stop(Point):
    id: str = Field(min_length=1, max_length=64, examples=["S1"])
    name: str = Field(default="", max_length=120)
    demand: int = Field(default=1, ge=0, le=100_000, description="Units to deliver")


class OptimizeRequest(BaseModel):
    depot: Depot
    stops: list[Stop] = Field(min_length=1, max_length=200)
    vehicles: int = Field(default=1, ge=1, le=50)
    vehicle_capacity: int = Field(ge=1, le=1_000_000, description="Max demand per vehicle")

    @model_validator(mode="after")
    def _stop_ids_unique(self) -> OptimizeRequest:
        seen: set[str] = set()
        duplicates: set[str] = set()
        for stop in self.stops:
            (duplicates if stop.id in seen else seen).add(stop.id)
        if duplicates:
            raise ValueError(f"duplicate stop ids: {sorted(duplicates)}")
        return self


class RouteOut(BaseModel):
    vehicle: int
    stop_ids: list[str]
    load: int
    distance_m: int


class OptimizeResponse(BaseModel):
    total_distance_m: int
    routes: list[RouteOut]
    unassigned_stop_ids: list[str]


class DistanceMatrixRequest(BaseModel):
    points: list[Point] = Field(min_length=2, max_length=100)


class DistanceMatrixResponse(BaseModel):
    unit: str = "meters"
    matrix: list[list[int]]


class NearbyStop(BaseModel):
    id: str
    name: str
    lat: float
    lng: float
    distance_m: int


class SeedResponse(BaseModel):
    inserted: int
