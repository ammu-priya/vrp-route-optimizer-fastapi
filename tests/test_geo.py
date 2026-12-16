import math

from app.geo import distance_matrix_m, haversine_m

KORAMANGALA = (12.9352, 77.6245)
INDIRANAGAR = (12.9784, 77.6408)


def test_same_point_is_zero():
    assert haversine_m(*KORAMANGALA, *KORAMANGALA) == 0


def test_one_degree_of_longitude_at_equator():
    # 2 * pi * R / 360 for the IUGG mean radius is about 111,195 m.
    assert math.isclose(haversine_m(0, 0, 0, 1), 111_195, abs_tol=10)


def test_bengaluru_neighbourhoods_are_a_few_kilometres_apart():
    distance = haversine_m(*KORAMANGALA, *INDIRANAGAR)
    assert 3_000 < distance < 6_000


def test_distance_matrix_is_symmetric_with_zero_diagonal():
    points = [KORAMANGALA, INDIRANAGAR, (13.0358, 77.5970)]
    matrix = distance_matrix_m(points)

    assert len(matrix) == 3 and all(len(row) == 3 for row in matrix)
    for i in range(3):
        assert matrix[i][i] == 0
        for j in range(3):
            assert matrix[i][j] == matrix[j][i]
            assert isinstance(matrix[i][j], int)


def test_distance_matrix_handles_single_point():
    assert distance_matrix_m([KORAMANGALA]) == [[0]]
