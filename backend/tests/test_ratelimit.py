from ingredia.ratelimit import FixedWindowLimiter


class _Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_blocks_after_limit_per_key() -> None:
    limiter = FixedWindowLimiter(limit=2, window_seconds=60, clock=_Clock())
    assert [limiter.allow("a") for _ in range(3)] == [True, True, False]
    assert limiter.allow("b") is True  # other clients are unaffected


def test_window_slides_and_allows_again() -> None:
    clock = _Clock()
    limiter = FixedWindowLimiter(limit=1, window_seconds=60, clock=clock)
    assert limiter.allow("a") is True
    assert limiter.allow("a") is False
    clock.now = 61.0
    assert limiter.allow("a") is True
