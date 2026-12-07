def compute_backoff(attempt: int, base: float = 1.0, cap: float = 30.0) -> float:
    return base * attempt
