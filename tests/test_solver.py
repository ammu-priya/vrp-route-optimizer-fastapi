import pytest

from app.geo import distance_matrix_m
from app.solver import solve_vrp

# Depot at index 0, then five stops spread around the depot.
POINTS = [
    (12.9352, 77.6245),  # depot
    (12.9784, 77.6408),
    (12.9698, 77.7500),
    (12.9308, 77.5838),
    (12.9116, 77.6474),
    (13.0031, 77.5643),
]
DEMANDS = [0, 2, 3, 1, 2, 2]


def _matrix():
    return distance_matrix_m(POINTS)


def test_every_stop_is_served_exactly_once():
    result = solve_vrp(_matrix(), DEMANDS, vehicles=2, capacity=10, time_limit_s=2)

    served = [node for route in result.routes for node in route.nodes]
    assert sorted(served) == [1, 2, 3, 4, 5]
    assert result.unassigned == []


def test_vehicle_capacity_is_never_exceeded():
    result = solve_vrp(_matrix(), DEMANDS, vehicles=2, capacity=5, time_limit_s=2)

    assert result.unassigned == []
    for route in result.routes:
        assert route.load <= 5
        assert route.load == sum(DEMANDS[n] for n in route.nodes)


def test_route_distance_matches_matrix_sum_including_return_to_depot():
    matrix = _matrix()
    result = solve_vrp(matrix, DEMANDS, vehicles=2, capacity=10, time_limit_s=2)

    for route in result.routes:
        path = [0, *route.nodes, 0]
        expected = sum(matrix[a][b] for a, b in zip(path, path[1:]))
        assert route.distance_m == expected


def test_oversized_stop_is_reported_as_unassigned_instead_of_failing():
    demands = [0, 2, 3, 1, 2, 50]  # node 5 can never fit in capacity 10
    result = solve_vrp(_matrix(), demands, vehicles=2, capacity=10, time_limit_s=2)

    assert result.unassigned == [5]
    served = sorted(node for route in result.routes for node in route.nodes)
    assert served == [1, 2, 3, 4]


def test_depot_only_instance_returns_empty_result():
    result = solve_vrp([[0]], [0], vehicles=1, capacity=10, time_limit_s=1)

    assert result.routes == []
    assert result.unassigned == []


def test_unused_vehicles_are_omitted_from_routes():
    two_nodes = distance_matrix_m(POINTS[:2])  # depot + one stop
    result = solve_vrp(two_nodes, [0, 1], vehicles=4, capacity=10, time_limit_s=1)

    assert len(result.routes) == 1
    assert result.routes[0].nodes == [1]


@pytest.mark.parametrize(
    "matrix, demands, message",
    [
        ([], [], "non-empty"),
        ([[0, 1], [1]], [0, 1], "square"),
        ([[0, 1], [1, 0]], [0], "one entry per matrix row"),
        ([[0, 1], [1, 0]], [1, 1], "zero demand"),
    ],
)
def test_invalid_inputs_are_rejected(matrix, demands, message):
    with pytest.raises(ValueError, match=message):
        solve_vrp(matrix, demands, vehicles=1, capacity=10, time_limit_s=1)
