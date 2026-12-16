import os

# Keep the solver's search budget short so the suite stays fast.
os.environ.setdefault("SOLVER_TIME_LIMIT_S", "2")
