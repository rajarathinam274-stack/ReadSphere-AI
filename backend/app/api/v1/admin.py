"""Administrative routes for role management and audit logs (FR-072, FR-077)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_trace_id, require_permission
from app.database.session import get_db
from app.models.entities import AuditLog, User
from app.schemas import AuditLogOut, RoleUpdateRequest, UserOut
from app.security.rbac import UserRole
from app.services.audit import record_audit_event

router = APIRouter(prefix="/admin", tags=["admin"])


@router.patch("/users/{user_id}/role", response_model=UserOut)
def update_user_role(
    user_id: str,
    payload: RoleUpdateRequest,
    request: Request,
    admin_user: User = Depends(require_permission("users:manage_roles")),
    db: Session = Depends(get_db),
) -> User:
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if target.role == UserRole.ADMIN.value and payload.role != UserRole.ADMIN:
        other_admins = db.scalar(
            select(func.count(User.id)).where(
                User.id != target.id,
                User.role == UserRole.ADMIN.value,
                User.status == "active",
            )
        )
        if not other_admins:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot demote the last active administrator.",
            )

    previous_role = target.role
    target.role = payload.role.value
    record_audit_event(
        db,
        actor_id=admin_user.id,
        action="admin.update_user_role",
        resource_type="user",
        resource_id=target.id,
        trace_id=get_trace_id(request),
        details={"previous_role": previous_role, "new_role": target.role},
    )
    db.commit()
    db.refresh(target)
    return target


@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    _: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
) -> list[AuditLog]:
    return list(
        db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)).all()
    )
