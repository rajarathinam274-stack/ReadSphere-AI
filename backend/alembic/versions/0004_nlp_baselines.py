"""Add Milestone 4 taxonomy categories, concepts, edition_concepts, and nlp_evaluation_runs."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004_nlp_baselines"
down_revision = "0003_ingestion_pipeline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "categories",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("slug", sa.String(length=120), nullable=False, unique=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column(
            "parent_id",
            sa.String(length=36),
            sa.ForeignKey("categories.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_categories_slug", "categories", ["slug"], unique=True)

    op.create_table(
        "book_categories",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "book_id",
            sa.String(length=36),
            sa.ForeignKey("books.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "category_id",
            sa.String(length=36),
            sa.ForeignKey("categories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source", sa.String(length=64), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("validation_status", sa.String(length=32), nullable=False),
        sa.Column("model_version", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("book_id", "category_id", "source", name="uq_book_category_source"),
    )
    op.create_index("ix_book_categories_book_id", "book_categories", ["book_id"], unique=False)
    op.create_index(
        "ix_book_categories_category_id", "book_categories", ["category_id"], unique=False
    )

    op.create_table(
        "concepts",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("slug", sa.String(length=160), nullable=False, unique=True),
        sa.Column("canonical_name", sa.String(length=200), nullable=False),
        sa.Column("domain", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("aliases", sa.JSON(), nullable=False),
        sa.Column("validation_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_concepts_slug", "concepts", ["slug"], unique=True)
    op.create_index("ix_concepts_canonical_name", "concepts", ["canonical_name"], unique=False)
    op.create_index("ix_concepts_domain", "concepts", ["domain"], unique=False)

    op.create_table(
        "edition_concepts",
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
            nullable=True,
        ),
        sa.Column(
            "chunk_id",
            sa.String(length=36),
            sa.ForeignKey("content_chunks.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "concept_id",
            sa.String(length=36),
            sa.ForeignKey("concepts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("surface_form", sa.String(length=200), nullable=False),
        sa.Column("source_span", sa.String(length=500), nullable=False),
        sa.Column("extraction_method", sa.String(length=64), nullable=False),
        sa.Column("model_version", sa.String(length=120), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("validation_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "edition_id",
            "chapter_id",
            "concept_id",
            "extraction_method",
            name="uq_edition_chapter_concept_method",
        ),
    )
    op.create_index("ix_edition_concepts_edition_id", "edition_concepts", ["edition_id"], unique=False)
    op.create_index("ix_edition_concepts_chapter_id", "edition_concepts", ["chapter_id"], unique=False)
    op.create_index("ix_edition_concepts_concept_id", "edition_concepts", ["concept_id"], unique=False)

    op.create_table(
        "nlp_evaluation_runs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("task_type", sa.String(length=64), nullable=False),
        sa.Column("model_name", sa.String(length=120), nullable=False),
        sa.Column("model_version", sa.String(length=64), nullable=False),
        sa.Column("dataset_version", sa.String(length=64), nullable=False),
        sa.Column("split_strategy", sa.String(length=120), nullable=False),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("metrics", sa.JSON(), nullable=False),
        sa.Column(
            "created_by_user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_nlp_evaluation_runs_task_type", "nlp_evaluation_runs", ["task_type"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_nlp_evaluation_runs_task_type", table_name="nlp_evaluation_runs")
    op.drop_table("nlp_evaluation_runs")
    op.drop_index("ix_edition_concepts_concept_id", table_name="edition_concepts")
    op.drop_index("ix_edition_concepts_chapter_id", table_name="edition_concepts")
    op.drop_index("ix_edition_concepts_edition_id", table_name="edition_concepts")
    op.drop_table("edition_concepts")
    op.drop_index("ix_concepts_domain", table_name="concepts")
    op.drop_index("ix_concepts_canonical_name", table_name="concepts")
    op.drop_index("ix_concepts_slug", table_name="concepts")
    op.drop_table("concepts")
    op.drop_index("ix_book_categories_category_id", table_name="book_categories")
    op.drop_index("ix_book_categories_book_id", table_name="book_categories")
    op.drop_table("book_categories")
    op.drop_index("ix_categories_slug", table_name="categories")
    op.drop_table("categories")
