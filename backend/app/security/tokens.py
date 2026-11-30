"""HS256 JWT creation and verification, backed by PyJWT.

Verification is delegated to the vetted PyJWT library (signature and algorithm
checks). Expiry is validated against an injectable clock so tests can exercise
expired-token paths deterministically.
"""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt

ALGORITHM = "HS256"
ISSUER = "readsphere-ai"
AUDIENCE = "readsphere-api"


class TokenError(ValueError):
    """Raised when a bearer token is malformed, expired, or fails signature verification."""


def create_access_token(
    subject: str,
    role: str,
    secret_key: str,
    expires_minutes: int = 60,
    now: datetime | None = None,
) -> tuple[str, str, datetime]:
    """Create a signed HS256 JWT access token and return (token, jti, expires_at)."""
    issued_at = now or datetime.now(UTC)
    expires_at = issued_at + timedelta(minutes=expires_minutes)
    jti = secrets.token_hex(16)

    payload = {
        "sub": subject,
        "role": role,
        "jti": jti,
        "type": "access",
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": int(issued_at.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, secret_key, algorithm=ALGORITHM)
    return token, jti, expires_at


def decode_access_token(
    token: str,
    secret_key: str,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Decode and validate an HS256 JWT access token.

    Signature, algorithm, issuer, and audience are verified by PyJWT with an
    explicit single-algorithm allow-list. Expiry is checked against `now`
    (defaults to the current UTC time).
    """
    try:
        payload = jwt.decode(
            token,
            secret_key,
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={"verify_exp": False},
        )
    except jwt.PyJWTError as exc:
        raise TokenError("Token signature, structure, issuer, or audience is invalid.") from exc

    if not isinstance(payload, dict):
        raise TokenError("Invalid token payload.")
    if payload.get("type") != "access" or not payload.get("sub") or not payload.get("jti"):
        raise TokenError("Invalid token claims.")

    current_ts = int((now or datetime.now(UTC)).timestamp())
    exp = payload.get("exp")
    if not isinstance(exp, int) or current_ts >= exp:
        raise TokenError("Access token has expired.")

    return payload
