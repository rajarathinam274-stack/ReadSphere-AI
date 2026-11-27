"""Initial ReadSphere AI Milestone 1 foundation schema."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0001_initial_foundation"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False, server_default="reader"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_role", "users", ["role"], unique=False)

    op.create_table(
        "user_preferences",
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("preferred_language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("interested_subjects", sa.JSON(), nullable=False),
        sa.Column("reading_goal", sa.String(length=255), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "revoked_tokens",
        sa.Column("jti", sa.String(length=64), primary_key=True),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_revoked_tokens_user_id", "revoked_tokens", ["user_id"], unique=False)

    op.create_table(
        "authors",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("biography", sa.Text(), nullable=True),
        sa.Column("external_id", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_authors_name", "authors", ["name"], unique=False)

    op.create_table(
        "books",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("subtitle", sa.String(length=300), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("subjects", sa.JSON(), nullable=False),
        sa.Column("publication_status", sa.String(length=32), nullable=False, server_default="draft"),
        sa.Column("created_by_user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_books_title", "books", ["title"], unique=False)
    op.create_index("ix_books_language", "books", ["language"], unique=False)
    op.create_index("ix_books_publication_status", "books", ["publication_status"], unique=False)

    op.create_table(
        "book_authors",
        sa.Column("book_id", sa.String(length=36), sa.ForeignKey("books.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("author_id", sa.String(length=36), sa.ForeignKey("authors.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("author_order", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("role", sa.String(length=64), nullable=False, server_default="author"),
        sa.UniqueConstraint("book_id", "author_id", name="uq_book_author"),
    )

    op.create_table(
        "content_rights",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("source_name", sa.String(length=200), nullable=False),
        sa.Column("source_url", sa.String(length=1000), nullable=True),
        sa.Column("copyright_owner", sa.String(length=255), nullable=True),
        sa.Column("licence_name", sa.String(length=120), nullable=False),
        sa.Column("licence_version", sa.String(length=64), nullable=True),
        sa.Column("jurisdiction", sa.String(length=64), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("allow_metadata", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("allow_storage", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("allow_local_processing", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("allow_external_llm", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("allow_derivatives", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("allow_display", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("allow_redistribution", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("allow_model_training", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("attribution_text", sa.Text(), nullable=True),
        sa.Column("evidence_notes", sa.Text(), nullable=True),
        sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("verified_by_user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_content_rights_verification_status", "content_rights", ["verification_status"], unique=False)

    op.create_table(
        "editions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("book_id", sa.String(length=36), sa.ForeignKey("books.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rights_id", sa.String(length=36), sa.ForeignKey("content_rights.id", ondelete="SET NULL"), nullable=True),
        sa.Column("isbn_10", sa.String(length=20), nullable=True),
        sa.Column("isbn_13", sa.String(length=20), nullable=True),
        sa.Column("publisher", sa.String(length=200), nullable=True),
        sa.Column("publication_date", sa.Date(), nullable=True),
        sa.Column("edition_label", sa.String(length=120), nullable=True),
        sa.Column("format_type", sa.String(length=32), nullable=False, server_default="digital"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_editions_book_id", "editions", ["book_id"], unique=False)
    op.create_index("ix_editions_rights_id", "editions", ["rights_id"], unique=False)
    op.create_index("ix_editions_isbn_13", "editions", ["isbn_13"], unique=False)

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("actor_id", sa.String(length=36), nullable=True),
        sa.Column("action", sa.String(length=120), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=64), nullable=True),
        sa.Column("trace_id", sa.String(length=64), nullable=True),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_logs_actor_id", "audit_logs", ["actor_id"], unique=False)
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_audit_logs_action", table_name="audit_logs")
    op.drop_index("ix_audit_logs_actor_id", table_name="audit_logs")
    op.drop_table("audit_logs")
    op.drop_index("ix_editions_isbn_13", table_name="editions")
    op.drop_index("ix_editions_rights_id", table_name="editions")
    op.drop_index("ix_editions_book_id", table_name="editions")
    op.drop_table("editions")
    op.drop_index("ix_content_rights_verification_status", table_name="content_rights")
    op.drop_table("content_rights")
    op.drop_table("book_authors")
    op.drop_index("ix_books_publication_status", table_name="books")
    op.drop_index("ix_books_language", table_name="books")
    op.drop_index("ix_books_title", table_name="books")
    op.drop_table("books")
    op.drop_index("ix_authors_name", table_name="authors")
    op.drop_table("authors")
    op.drop_index("ix_revoked_tokens_user_id", table_name="revoked_tokens")
    op.drop_table("revoked_tokens")
    op.drop_table("user_preferences")
    op.drop_index("ix_users_role", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
