from intervals import merge_intervals


def test_nested_interval():
    assert merge_intervals([[1, 10], [2, 5]]) == [[1, 10]]


def test_overlapping_and_disjoint():
    assert merge_intervals([[1, 3], [2, 6], [8, 10], [15, 18]]) == [[1, 6], [8, 10], [15, 18]]
    assert merge_intervals([]) == []
