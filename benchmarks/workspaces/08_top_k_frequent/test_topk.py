from topk import top_k_frequent


def test_top_k():
    assert top_k_frequent([1, 1, 1, 2, 2, 3], 2) == [1, 2]
    assert top_k_frequent([4, 4, 4, 4], 1) == [4]
    assert top_k_frequent([], 2) == []
