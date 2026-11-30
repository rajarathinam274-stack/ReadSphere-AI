"""Authentication routes: register, login, logout."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, get_trace_id
from app.core.config import get_settings
from app.core.rate_limit import enforce_auth_rate_limit
from app.database.session import get_db
from app.models.entities import RevokedToken, User, UserPreferences
from app.schemas import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.security.passwords import hash_password, verify_password
from app.security.rbac import UserRole
from app.security.tokens import create_access_token
from app.services.audit import record_audit_event

router = APIRouter(prefix="/auth", tags=["auth"])

# Pre-computed PBKDF2 hash used to equalize response timing between
# "unknown email" and "wrong password" login attempts (mitigates user enumeration).
_DUMMY_PASSWORD_HASH = (
    "pbkdf2_sha256$310000$6N0MkiBz4i_6_X7_LTmTEQ=="
    "$emneQEA0HktBWJ1aIb8CFZ-F5D1Hw23Yhppovdh-F_I="
)


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    enforce_auth_rate_limit(request)
    normalized_email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=normalized_email,
        display_name=payload.display_name.strip(),
        password_hash=hash_password(payload.password),
        role=UserRole.READER.value,
        status="active",
    )
    user.preferences = UserPreferences(preferred_language="en", interested_subjects=[])
    db.add(user)
    db.flush()

    record_audit_event(
        db,
        actor_id=user.id,
        action="auth.register",
        resource_type="user",
        resource_id=user.id,
        trace_id=get_trace_id(request),
        details={"role": user.role},
    )
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    enforce_auth_rate_limit(request)
    normalized_email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    # Verify against a dummy hash when the email is unknown so the response time
    # does not reveal whether the account exists.
    password_ok = verify_password(
        payload.password, user.password_hash if user is not None else _DUMMY_PASSWORD_HASH
    )
    if user is None or not password_ok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is not active.",
        )

    settings = get_settings()
    token, _, expires_at = create_access_token(
        subject=user.id,
        role=user.role,
        secret_key=settings.secret_key,
        expires_minutes=settings.access_token_expire_minutes,
    )
    record_audit_event(
        db,
        actor_id=user.id,
        action="auth.login",
        resource_type="user",
        resource_id=user.id,
        trace_id=get_trace_id(request),
    )
    db.commit()
    return TokenResponse(access_token=token, expires_at=expires_at)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> None:
    if db.get(RevokedToken, auth.token_jti) is None:
        db.add(
            RevokedToken(
                jti=auth.token_jti,
                user_id=auth.user.id,
                expires_at=datetime.fromtimestamp(auth.token_exp, tz=UTC),
            )
        )
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="auth.logout",
        resource_type="user",
        resource_id=auth.user.id,
        trace_id=get_trace_id(request),
    )
    db.commit()
