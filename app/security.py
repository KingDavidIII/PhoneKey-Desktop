from __future__ import annotations

import secrets
import time
from dataclasses import dataclass, field
from urllib.parse import urlsplit


def token_matches(candidate: str | None, expected: str) -> bool:
    if candidate is None:
        return False
    return secrets.compare_digest(candidate, expected)


def bearer_token_from_authorization(
    value: str | None,
) -> str | None:
    if value is None:
        return None

    scheme, separator, credentials = value.partition(" ")
    token = credentials.strip()

    if separator != " " or scheme.casefold() != "bearer" or not token:
        return None

    if any(character.isspace() for character in token):
        return None

    return token


def origin_matches_host(origin: str | None, host_header: str | None) -> bool:
    """Reject cross-origin browser connections while permitting non-browser clients."""

    if not origin:
        return True
    if not host_header:
        return False

    parsed = urlsplit(origin)
    return parsed.scheme in {"http", "https"} and parsed.netloc.casefold() == host_header.casefold()


@dataclass(slots=True)
class TokenBucket:
    refill_rate: float
    capacity: float
    tokens: float = field(init=False)
    updated_at: float = field(default_factory=time.monotonic)

    def __post_init__(self) -> None:
        if self.refill_rate <= 0 or self.capacity <= 0:
            raise ValueError("Token-bucket limits must be positive.")
        self.tokens = self.capacity

    def consume(self, amount: float = 1.0) -> bool:
        now = time.monotonic()
        elapsed = max(0.0, now - self.updated_at)
        self.updated_at = now
        self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_rate)

        if self.tokens < amount:
            return False

        self.tokens -= amount
        return True
