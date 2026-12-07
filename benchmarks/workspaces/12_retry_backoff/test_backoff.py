from backoff import compute_backoff


def test_exponential_backoff():
    assert compute_backoff(0, base=1.0, cap=30.0) == 1.0
    assert compute_backoff(1, base=1.0, cap=30.0) == 2.0
    assert compute_backoff(3, base=1.0, cap=30.0) == 8.0


def test_backoff_cap():
    assert compute_backoff(10, base=1.0, cap=30.0) == 30.0
