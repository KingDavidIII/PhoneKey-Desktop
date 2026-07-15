from __future__ import annotations

from app.security import TokenBucket, origin_matches_host, token_matches


def test_token_comparison() -> None:
    assert token_matches("correct-token", "correct-token")
    assert not token_matches("wrong-token", "correct-token")
    assert not token_matches(None, "correct-token")


def test_same_origin_is_allowed() -> None:
    assert origin_matches_host("http://192.168.1.20:8080", "192.168.1.20:8080")
    assert not origin_matches_host("http://evil.example", "192.168.1.20:8080")


def test_token_bucket_rejects_excess_burst() -> None:
    limiter = TokenBucket(refill_rate=1.0, capacity=2.0)
    assert limiter.consume()
    assert limiter.consume()
    assert not limiter.consume()
