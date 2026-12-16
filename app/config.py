"""Runtime configuration read from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str | None
    solver_time_limit_s: int
    unassigned_penalty: int


def get_settings() -> Settings:
    """Read settings on every call so tests can change the environment."""
    return Settings(
        database_url=os.getenv("DATABASE_URL") or None,
        solver_time_limit_s=int(os.getenv("SOLVER_TIME_LIMIT_S", "5")),
        # Cost of leaving a stop unassigned, in metres. Must dominate any
        # realistic route length so the solver serves stops whenever it can.
        unassigned_penalty=int(os.getenv("UNASSIGNED_PENALTY", "100000000")),
    )
