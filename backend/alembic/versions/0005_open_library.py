"""Remember which books were added from Open Library.

Revision ID: 0005_open_library
Revises: 0004_nlp_baselines
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0005_open_library"
down_revision = "0004_nlp_baselines"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("books", sa.Column("open_library_id", sa.String(length=32), nullable=True))
    op.add_column("books", sa.Column("open_library_cover", sa.Integer(), nullable=True))
    op.create_index("ix_books_open_library_id", "books", ["open_library_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_books_open_library_id", table_name="books")
    op.drop_column("books", "open_library_cover")
    op.drop_column("books", "open_library_id")
