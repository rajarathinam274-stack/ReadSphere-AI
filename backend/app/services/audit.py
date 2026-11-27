"""Audit logging helper for security- and rights-sensitive actions."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.entities import AuditLog


def record_audit_event(
    db: Session,
    *,
    actor_id: str | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    trace_id: str | None = None,
    details: dict | None = None,
) -> AuditLog:
    """Persist a structured audit log entry without sensitive content or secrets."""
    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        trace_id=trace_id,
        details=details or {},
    )
    db.add(entry)
    return entry
