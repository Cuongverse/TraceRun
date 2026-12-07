class TokenBucket:
    def __init__(self, capacity: float, refill_rate: float) -> None:
        self.capacity = capacity
        self.refill_rate = refill_rate
        self.tokens = capacity
        self.last_ts = 0.0

    def allow(self, now: float, cost: float = 1.0) -> bool:
        elapsed = max(0.0, now - self.last_ts)
        self.tokens = self.tokens + elapsed * self.refill_rate
        self.last_ts = now
        if self.tokens >= cost:
            self.tokens -= cost
            return True
        return False
