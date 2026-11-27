"""HS256 JWT creation and verification using Python standard library cryptography."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any


class TokenError(ValueError):
    """Raised when a bearer token is malformed, expired, or fails signature verification."""


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode((segment + padding).encode("ascii"))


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

    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": subject,
        "role": role,
        "jti": jti,
        "type": "access",
        "iat": int(issued_at.timestamp()),
        "exp": int(expires_at.timestamp()),
    }

    header_b64 = _b64url_encode(
        json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    payload_b64 = _b64url_encode(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    signature = hmac.new(secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    token = f"{header_b64}.{payload_b64}.{_b64url_encode(signature)}"
    return token, jti, expires_at


def decode_access_token(
    token: str,
    secret_key: str,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Decode and validate an HS256 JWT access token."""
    parts = token.split(".")
    if len(parts) != 3:
        raise TokenError("Malformed JWT structure.")

    header_b64, payload_b64, sig_b64 = parts
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()

    try:
        provided_sig = _b64url_decode(sig_b64)
        header = json.loads(_b64url_decode(header_b64).decode("utf-8"))
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise TokenError("Invalid token encoding.") from exc

    if not hmac.compare_digest(provided_sig, expected_sig):
        raise TokenError("Invalid token signature.")
    if header.get("alg") != "HS256":
        raise TokenError("Unsupported token algorithm.")
    if payload.get("type") != "access" or not payload.get("sub") or not payload.get("jti"):
        raise TokenError("Invalid token claims.")

    current_ts = int((now or datetime.now(UTC)).timestamp())
    exp = payload.get("exp")
    if not isinstance(exp, int) or current_ts >= exp:
        raise TokenError("Access token has expired.")

    return payload
