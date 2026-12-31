"""Rules about user accounts that more than one route has to keep."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.entities import User
from app.security.rbac import UserRole


def is_last_admin(db: Session, user: User) -> bool:
    """True when nobody else could administer the library without this account."""
    if user.role != UserRole.ADMIN.value:
        return False
    others = db.scalar(
        select(func.count(User.id)).where(
            User.id != user.id,
            User.role == UserRole.ADMIN.value,
            User.status == "active",
        )
    )
    return not others
