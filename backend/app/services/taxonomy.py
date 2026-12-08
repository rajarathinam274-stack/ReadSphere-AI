"""Domain subject taxonomy definitions and idempotent database seeding (M4)."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import Category


@dataclass(frozen=True)
class TaxonomyCategorySpec:
    slug: str
    name: str
    description: str


DOMAIN_TAXONOMY: tuple[TaxonomyCategorySpec, ...] = (
    TaxonomyCategorySpec(
        slug="computer-science-ai",
        name="Computer Science & AI",
        description="Algorithms, machine learning, NLP, information retrieval, knowledge graphs.",
    ),
    TaxonomyCategorySpec(
        slug="systems-networking",
        name="Systems & Networking",
        description=(
            "Distributed systems, operating systems, databases, consensus, fault tolerance."
        ),
    ),
    TaxonomyCategorySpec(
        slug="mathematics-statistics",
        name="Mathematics & Statistics",
        description="Linear algebra, probability theory, statistical inference, optimization.",
    ),
    TaxonomyCategorySpec(
        slug="physics-engineering",
        name="Physics & Engineering",
        description="Classical mechanics, thermodynamics, electromagnetism, control systems.",
    ),
    TaxonomyCategorySpec(
        slug="biology-life-sciences",
        name="Biology & Life Sciences",
        description="Genetics, cellular biology, neuroscience, ecology, biochemistry.",
    ),
    TaxonomyCategorySpec(
        slug="history-humanities",
        name="History & Humanities",
        description="Historical analysis, philosophy, ethics, historiography, civic institutions.",
    ),
    TaxonomyCategorySpec(
        slug="economics-finance",
        name="Economics & Finance",
        description="Microeconomics, macroeconomics, market design, monetary policy, econometrics.",
    ),
    TaxonomyCategorySpec(
        slug="education-learning-science",
        name="Education & Learning Science",
        description="Cognitive psychology, pedagogy, memory consolidation, formative assessment.",
    ),
)

TAXONOMY_BY_SLUG = {item.slug: item for item in DOMAIN_TAXONOMY}


def ensure_taxonomy_seeded(db: Session) -> dict[str, Category]:
    """Ensure all canonical domain taxonomy categories exist in the database."""
    existing = {
        cat.slug: cat
        for cat in db.scalars(select(Category)).all()
    }
    created_any = False
    for spec in DOMAIN_TAXONOMY:
        if spec.slug not in existing:
            cat = Category(
                slug=spec.slug,
                name=spec.name,
                description=spec.description,
            )
            db.add(cat)
            existing[spec.slug] = cat
            created_any = True
    if created_any:
        db.flush()
    return existing
