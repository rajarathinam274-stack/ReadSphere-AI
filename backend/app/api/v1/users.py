"""User profile, preferences, data export, and account deletion routes (FR-004, FR-005)."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, get_current_user, get_trace_id
from app.database.session import get_db
from app.models.entities import (
    AuditLog,
    Bookmark,
    Highlight,
    ReadingNote,
    ReadingProgress,
    RevokedToken,
    User,
    UserPreferences,
)
from app.schemas import UserOut, UserUpdateRequest
from app.services.accounts import is_last_admin
from app.services.audit import record_audit_event

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserOut)
def get_me(user: User = Depends(get_current_user)) -> User:
    return user


@router.patch("/me", response_model=UserOut)
def update_me(
    payload: UserUpdateRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    if payload.display_name is not None:
        user.display_name = payload.display_name.strip()

    prefs = user.preferences
    if prefs is None:
        prefs = UserPreferences(user_id=user.id, preferred_language="en", interested_subjects=[])
        db.add(prefs)
        user.preferences = prefs

    if payload.preferred_language is not None:
        prefs.preferred_language = payload.preferred_language.strip()
    if payload.interested_subjects is not None:
        prefs.interested_subjects = [s.strip() for s in payload.interested_subjects if s.strip()]
    if payload.reading_goal is not None:
        prefs.reading_goal = payload.reading_goal.strip() or None

    record_audit_event(
        db,
        actor_id=user.id,
        action="users.update_profile",
        resource_type="user",
        resource_id=user.id,
        trace_id=get_trace_id(request),
    )
    db.commit()
    db.refresh(user)
    return user


@router.get("/me/export")
def export_my_data(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Export the authenticated user's profile, preferences, and audit summary (FR-005)."""
    audit_entries = db.scalars(
        select(AuditLog)
        .where(AuditLog.actor_id == user.id)
        .order_by(AuditLog.created_at.desc())
        .limit(200)
    ).all()
    progress_rows = db.scalars(
        select(ReadingProgress).where(ReadingProgress.user_id == user.id)
    ).all()
    bookmark_rows = db.scalars(select(Bookmark).where(Bookmark.user_id == user.id)).all()
    highlight_rows = db.scalars(select(Highlight).where(Highlight.user_id == user.id)).all()
    note_rows = db.scalars(select(ReadingNote).where(ReadingNote.user_id == user.id)).all()

    record_audit_event(
        db,
        actor_id=user.id,
        action="users.export_data",
        resource_type="user",
        resource_id=user.id,
        trace_id=get_trace_id(request),
    )
    db.commit()

    return {
        "exported_at": datetime.now(UTC).isoformat(),
        "user": {
            "id": user.id,
            "email": user.email,
            "display_name": user.display_name,
            "role": user.role,
            "created_at": user.created_at.isoformat(),
        },
        "preferences": {
            "preferred_language": user.preferences.preferred_language if user.preferences else "en",
            "interested_subjects": user.preferences.interested_subjects if user.preferences else [],
            "reading_goal": user.preferences.reading_goal if user.preferences else None,
        },
        "reading_progress": [
            {
                "edition_id": row.edition_id,
                "location": row.location,
                "progress": row.progress,
                "updated_at": row.updated_at.isoformat(),
            }
            for row in progress_rows
        ],
        "bookmarks": [
            {
                "id": row.id,
                "edition_id": row.edition_id,
                "location": row.location,
                "label": row.label,
                "created_at": row.created_at.isoformat(),
            }
            for row in bookmark_rows
        ],
        "highlights": [
            {
                "id": row.id,
                "edition_id": row.edition_id,
                "location": row.location,
                "selected_text": row.selected_text,
                "color": row.color,
                "created_at": row.created_at.isoformat(),
            }
            for row in highlight_rows
        ],
        "reading_notes": [
            {
                "id": row.id,
                "edition_id": row.edition_id,
                "location": row.location,
                "content": row.content,
                "visibility": row.visibility,
                "created_at": row.created_at.isoformat(),
            }
            for row in note_rows
        ],
        "activity_events": [
            {
                "action": entry.action,
                "resource_type": entry.resource_type,
                "resource_id": entry.resource_id,
                "created_at": entry.created_at.isoformat(),
            }
            for entry in audit_entries
        ],
    }


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> None:
    """Delete the user's account and all associated personal data (FR-005).

    Revoked-token rows for the user are purged explicitly — personal annotations
    and progress rows are removed by ON DELETE CASCADE (SQLite FK enforcement is
    enabled in app.database.session). The audit entry keeps the acting user id
    for accountability before the row is deleted.
    """
    if is_last_admin(db, auth.user):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You are the only administrator. Give someone else that role first.",
        )

    user_id = auth.user.id
    db.execute(delete(RevokedToken).where(RevokedToken.user_id == user_id))
    record_audit_event(
        db,
        actor_id=user_id,
        action="users.delete_self",
        resource_type="user",
        resource_id=user_id,
        trace_id=get_trace_id(request),
    )
    db.delete(auth.user)
    db.commit()
