"""Role-based access control definitions and authorization helpers."""

from __future__ import annotations

from enum import StrEnum


class UserRole(StrEnum):
    READER = "reader"
    RESEARCHER = "researcher"
    LIBRARIAN = "librarian"
    ADMIN = "admin"


ROLE_PERMISSIONS: dict[UserRole, frozenset[str]] = {
    UserRole.READER: frozenset(
        {
            "catalogue:read",
            "profile:manage_own",
        }
    ),
    UserRole.RESEARCHER: frozenset(
        {
            "catalogue:read",
            "profile:manage_own",
            "research:multi_book",
        }
    ),
    UserRole.LIBRARIAN: frozenset(
        {
            "catalogue:read",
            "catalogue:write",
            "catalogue:read_unpublished",
            "rights:manage",
            "profile:manage_own",
        }
    ),
    UserRole.ADMIN: frozenset(
        {
            "catalogue:read",
            "catalogue:write",
            "catalogue:read_unpublished",
            "rights:manage",
            "profile:manage_own",
            "research:multi_book",
            "users:manage_roles",
            "audit:read",
        }
    ),
}


def has_permission(role: str | UserRole, permission: str) -> bool:
    """Return True if the given role grants the requested permission string."""
    try:
        parsed = UserRole(role)
    except ValueError:
        return False
    return permission in ROLE_PERMISSIONS[parsed]
