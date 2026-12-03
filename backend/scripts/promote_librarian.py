"""Promote an existing account from a trusted shell: python scripts/promote_librarian.py EMAIL."""

import sys

from sqlalchemy import select

from app.database.session import get_session_factory
from app.models.entities import User

if len(sys.argv) != 2:
    raise SystemExit("Usage: python -m scripts.promote_librarian EMAIL")
with get_session_factory()() as db:
    user = db.scalar(select(User).where(User.email == sys.argv[1].strip().lower()))
    if user is None:
        raise SystemExit("Account not found. Register it first.")
    user.role = "librarian"
    db.commit()
    print("Account promoted to librarian.")
