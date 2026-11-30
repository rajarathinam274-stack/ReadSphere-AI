"""Dependency-free fixed-window rate limiter for authentication endpoints.

Protects /auth/login and /auth/register against online brute-force and
credential-stuffing attacks. The limiter is process-local (suitable for the
single-process modular monolith); swap for a shared Redis-backed limiter when
running multiple replicas.
"""

from __future__ import annotations

import threading
import time
from collections import deque

from fastapi import HTTPException, Request, status


class RateLimiter:
    """Fixed-window sliding rate limiter keyed by an arbitrary string."""

    def __init__(self, max_requests: int, window_seconds: float = 60.0) -> None:
        if max_requests < 1:
            raise ValueError("max_requests must be at least 1.")
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        """Record a hit for `key` and return True if it is within the limit."""
        now = time.monotonic()
        with self._lock:
            hits = self._hits.get(key)
            if hits is None:
                hits = deque()
                self._hits[key] = hits
            while hits and now - hits[0] >= self.window_seconds:
                hits.popleft()
            if len(hits) >= self.max_requests:
                return False
            hits.append(now)
            # Bound memory: evict stale buckets when the map grows large.
            if len(self._hits) > 10_000:
                stale = [
                    k for k, v in self._hits.items()
                    if not v or now - v[-1] >= self.window_seconds
                ]
                for k in stale:
                    del self._hits[k]
            return True


# Shared limiter for auth endpoints. 30 attempts per minute per client IP is
# generous for humans and tight for password-guessing tools.
_auth_limiter = RateLimiter(max_requests=30, window_seconds=60.0)


def client_ip(request: Request) -> str:
    """Best-effort client identifier (test clients report 'testclient')."""
    if request.client and request.client.host:
        return request.client.host
    forwarded = request.headers.get("x-forwarded-for")
    return forwarded.split(",")[0].strip() if forwarded else "unknown"


def enforce_auth_rate_limit(request: Request) -> None:
    """Raise HTTP 429 if this client exceeded the auth attempt budget."""
    if not _auth_limiter.allow(client_ip(request)):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Please wait a minute and try again.",
            headers={"Retry-After": "60"},
        )
