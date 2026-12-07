from binary_search import binarySearch


def test_found_middle():
    assert binarySearch([1, 3, 5, 7, 9, 11], 7) == 3


def test_found_boundaries():
    arr = [1, 3, 5, 7, 9]
    assert binarySearch(arr, 1) == 0
    assert binarySearch(arr, 9) == 4


def test_not_found():
    assert binarySearch([1, 3, 5, 7], 4) == -1
    assert binarySearch([], 10) == -1
