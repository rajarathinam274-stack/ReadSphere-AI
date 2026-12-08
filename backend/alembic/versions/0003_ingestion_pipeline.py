"""Add Milestone 3 edition_files, content_chunks, and ingestion_jobs tables."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003_ingestion_pipeline"
down_revision = "0002_reader_and_annotations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "edition_files",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "edition_id",
            sa.String(length=36),
            sa.ForeignKey("editions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "uploaded_by_user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("file_format", sa.String(length=16), nullable=False),
        sa.Column("mime_type", sa.String(length=120), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("sha256_checksum", sa.String(length=64), nullable=False),
        sa.Column("storage_key", sa.String(length=500), nullable=False),
        sa.Column("validation_status", sa.String(length=32), nullable=False),
        sa.Column("approval_status", sa.String(length=32), nullable=False),
        sa.Column("needs_ocr", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("edition_id", "sha256_checksum", name="uq_edition_file_checksum"),
    )
    op.create_index("ix_edition_files_edition_id", "edition_files", ["edition_id"], unique=False)
    op.create_index(
        "ix_edition_files_sha256_checksum", "edition_files", ["sha256_checksum"], unique=False
    )

    op.create_table(
        "content_chunks",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "edition_id",
            sa.String(length=36),
            sa.ForeignKey("editions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "chapter_id",
            sa.String(length=36),
            sa.ForeignKey("chapters.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content_text", sa.Text(), nullable=False),
        sa.Column("char_count", sa.Integer(), nullable=False),
        sa.Column("token_estimate", sa.Integer(), nullable=False),
        sa.Column("location_metadata", sa.JSON(), nullable=False),
        sa.Column("checksum", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("edition_id", "chunk_index", name="uq_edition_chunk_index"),
    )
    op.create_index("ix_content_chunks_edition_id", "content_chunks", ["edition_id"], unique=False)
    op.create_index("ix_content_chunks_chapter_id", "content_chunks", ["chapter_id"], unique=False)

    op.create_table(
        "ingestion_jobs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "edition_id",
            sa.String(length=36),
            sa.ForeignKey("editions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "edition_file_id",
            sa.String(length=36),
            sa.ForeignKey("edition_files.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "triggered_by_user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False, unique=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("stage", sa.String(length=64), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("stats", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_ingestion_jobs_edition_id", "ingestion_jobs", ["edition_id"], unique=False)
    op.create_index(
        "ix_ingestion_jobs_edition_file_id", "ingestion_jobs", ["edition_file_id"], unique=False
    )
    op.create_index(
        "ix_ingestion_jobs_idempotency_key", "ingestion_jobs", ["idempotency_key"], unique=True
    )
    op.create_index("ix_ingestion_jobs_status", "ingestion_jobs", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_ingestion_jobs_status", table_name="ingestion_jobs")
    op.drop_index("ix_ingestion_jobs_idempotency_key", table_name="ingestion_jobs")
    op.drop_index("ix_ingestion_jobs_edition_file_id", table_name="ingestion_jobs")
    op.drop_index("ix_ingestion_jobs_edition_id", table_name="ingestion_jobs")
    op.drop_table("ingestion_jobs")
    op.drop_index("ix_content_chunks_chapter_id", table_name="content_chunks")
    op.drop_index("ix_content_chunks_edition_id", table_name="content_chunks")
    op.drop_table("content_chunks")
    op.drop_index("ix_edition_files_sha256_checksum", table_name="edition_files")
    op.drop_index("ix_edition_files_edition_id", table_name="edition_files")
    op.drop_table("edition_files")
