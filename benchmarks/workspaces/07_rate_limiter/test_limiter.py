from limiter import TokenBucket


def test_bucket_caps_at_capacity():
    bucket = TokenBucket(capacity=3.0, refill_rate=1.0)
    assert bucket.allow(now=100.0, cost=3.0) is True
    # Should not have accumulated 100 extra tokens while idle
    assert bucket.allow(now=100.0, cost=1.0) is False


def test_refill_over_time():
    bucket = TokenBucket(capacity=2.0, refill_rate=1.0)
    assert bucket.allow(now=0.0, cost=2.0) is True
    assert bucket.allow(now=1.5, cost=1.0) is True
    assert bucket.allow(now=1.5, cost=1.0) is False
