"""Capacitated Vehicle Routing Problem (CVRP) solver built on Google OR-Tools.

Node 0 of the distance matrix is the depot. Every other node is a stop.
Each vehicle starts and ends at the depot and carries at most `capacity`
units of demand. Stops that cannot be served are dropped with a penalty
rather than failing the whole request.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ortools.constraint_solver import pywrapcp, routing_enums_pb2


class SolverError(RuntimeError):
    """Raised when OR-Tools returns no solution within the time limit."""


@dataclass(frozen=True)
class RouteResult:
    vehicle: int
    nodes: list[int]  # matrix indices of stops, in visiting order (depot excluded)
    load: int
    distance_m: int


@dataclass(frozen=True)
class SolveResult:
    routes: list[RouteResult] = field(default_factory=list)  # non-empty routes only
    unassigned: list[int] = field(default_factory=list)  # matrix indices of dropped stops


def solve_vrp(
    distance_matrix: list[list[int]],
    demands: list[int],
    vehicles: int,
    capacity: int,
    time_limit_s: int = 5,
    unassigned_penalty: int = 100_000_000,
) -> SolveResult:
    """Solve a CVRP instance.

    Args:
        distance_matrix: square matrix of integer metres; index 0 is the depot.
        demands: demand per node; ``demands[0]`` must be 0.
        vehicles: number of identical vehicles available.
        capacity: maximum total demand per vehicle.
        time_limit_s: wall-clock budget for the metaheuristic search.
        unassigned_penalty: objective cost for leaving one stop unserved.
    """
    n = len(distance_matrix)
    if n == 0 or any(len(row) != n for row in distance_matrix):
        raise ValueError("distance_matrix must be a non-empty square matrix")
    if len(demands) != n:
        raise ValueError("demands must have one entry per matrix row")
    if demands[0] != 0:
        raise ValueError("the depot (index 0) must have zero demand")
    if n == 1:  # depot only, nothing to route
        return SolveResult()

    manager = pywrapcp.RoutingIndexManager(n, vehicles, 0)
    routing = pywrapcp.RoutingModel(manager)

    def distance_callback(from_index: int, to_index: int) -> int:
        return distance_matrix[manager.IndexToNode(from_index)][manager.IndexToNode(to_index)]

    transit_index = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_index)

    def demand_callback(from_index: int) -> int:
        return demands[manager.IndexToNode(from_index)]

    demand_index = routing.RegisterUnaryTransitCallback(demand_callback)
    routing.AddDimensionWithVehicleCapacity(
        demand_index,
        0,  # no slack
        [capacity] * vehicles,
        True,  # start cumulative load at zero
        "Capacity",
    )

    # Each stop may be dropped, at a cost, so one oversized stop cannot make
    # the whole instance infeasible.
    for node in range(1, n):
        routing.AddDisjunction([manager.NodeToIndex(node)], unassigned_penalty)

    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    )
    params.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    )
    params.time_limit.seconds = time_limit_s

    solution = routing.SolveWithParameters(params)
    if solution is None:
        raise SolverError("no solution found within the time limit")

    routes: list[RouteResult] = []
    for vehicle in range(vehicles):
        index = routing.Start(vehicle)
        nodes: list[int] = []
        load = 0
        distance = 0
        previous_node = 0
        while not routing.IsEnd(index):
            node = manager.IndexToNode(index)
            if node != 0:
                nodes.append(node)
                load += demands[node]
            distance += distance_matrix[previous_node][node]
            previous_node = node
            index = solution.Value(routing.NextVar(index))
        distance += distance_matrix[previous_node][0]  # return to depot
        if nodes:
            routes.append(RouteResult(vehicle=vehicle, nodes=nodes, load=load, distance_m=distance))

    unassigned = [
        node
        for node in range(1, n)
        # A dropped node is "unperformed": its next pointer is itself.
        if solution.Value(routing.NextVar(manager.NodeToIndex(node))) == manager.NodeToIndex(node)
    ]

    return SolveResult(routes=routes, unassigned=unassigned)
