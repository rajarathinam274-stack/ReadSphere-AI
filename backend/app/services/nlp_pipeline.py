"""Rights-aware NLP analysis & evaluation persistence service (M4)."""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.models.entities import (
    BookCategory,
    Concept,
    ContentChunk,
    Edition,
    EditionConcept,
    NlpEvaluationRun,
)
from app.services.audit import record_audit_event
from app.services.concept_extraction import (
    CONCEPT_EXTRACTOR_VERSION,
    CURATED_BY_SLUG,
    evaluate_concept_extraction,
    extract_concepts_from_text,
)
from app.services.nlp_classification import evaluate_classifiers, predict_book_categories
from app.services.rights_policy import RightsOperation, evaluate_rights
from app.services.taxonomy import ensure_taxonomy_seeded


class NlpProcessingBlockedError(PermissionError):
    """Raised when edition rights do not allow local NLP processing or display."""


def assert_edition_nlp_rights(
    edition: Edition, operation: RightsOperation = RightsOperation.LOCAL_PROCESSING
) -> None:
    if edition.rights is None:
        raise NlpProcessingBlockedError("Edition has no content_rights record attached.")
    decision = evaluate_rights(
        verification_status=edition.rights.verification_status,
        operation=operation,
        allow_metadata=edition.rights.allow_metadata,
        allow_storage=edition.rights.allow_storage,
        allow_local_processing=edition.rights.allow_local_processing,
        allow_external_llm=edition.rights.allow_external_llm,
        allow_derivatives=edition.rights.allow_derivatives,
        allow_display=edition.rights.allow_display,
        allow_redistribution=edition.rights.allow_redistribution,
        allow_model_training=edition.rights.allow_model_training,
        access_expires_at=edition.access_expires_at,
    )
    if not decision.allowed:
        raise NlpProcessingBlockedError(decision.reason)


def analyze_edition(
    db: Session,
    *,
    edition_id: str,
    classifier_type: str,
    include_noun_phrases: bool,
    actor_id: str | None,
    trace_id: str | None = None,
) -> tuple[Edition, list[BookCategory], list[EditionConcept]]:
    """Run TF-IDF subject classification and concept extraction on an authorized edition."""
    edition = db.scalar(
        select(Edition)
        .options(
            selectinload(Edition.book),
            selectinload(Edition.rights),
            selectinload(Edition.chapters),
        )
        .where(Edition.id == edition_id)
    )
    if edition is None:
        raise LookupError("Edition not found.")

    assert_edition_nlp_rights(edition, RightsOperation.LOCAL_PROCESSING)
    if not edition.chapters:
        raise ValueError("Edition has no extracted chapters to analyze.")

    categories_by_slug = ensure_taxonomy_seeded(db)

    combined_text = "\n\n".join(
        part
        for part in [
            edition.book.title,
            edition.book.description or "",
            *(f"{ch.title}\n{ch.content_text}" for ch in edition.chapters),
        ]
        if part
    )
    predictions = predict_book_categories(combined_text, classifier_type=classifier_type, top_k=2)

    source_tag = f"nlp_{classifier_type}"
    db.execute(
        delete(BookCategory).where(
            BookCategory.book_id == edition.book_id,
            BookCategory.source == source_tag,
            BookCategory.validation_status == "ai_suggested",
        )
    )
    db.flush()

    for pred in predictions:
        cat = categories_by_slug.get(pred.category_slug)
        if cat is None:
            continue
        existing_link = db.scalar(
            select(BookCategory).where(
                BookCategory.book_id == edition.book_id,
                BookCategory.category_id == cat.id,
                BookCategory.source == source_tag,
            )
        )
        if existing_link is None:
            db.add(
                BookCategory(
                    book_id=edition.book_id,
                    category_id=cat.id,
                    source=source_tag,
                    confidence=pred.confidence,
                    validation_status="ai_suggested",
                    model_version=pred.model_version,
                )
            )

    # Preserve human_reviewed / rejected links while replacing prior AI suggestions idempotently
    db.execute(
        delete(EditionConcept).where(
            EditionConcept.edition_id == edition.id,
            EditionConcept.validation_status == "ai_suggested",
        )
    )
    db.flush()

    existing_concepts = {c.slug: c for c in db.scalars(select(Concept)).all()}
    preserved_keys = {
        (row.chapter_id, row.concept_id, row.extraction_method)
        for row in db.scalars(
            select(EditionConcept).where(EditionConcept.edition_id == edition.id)
        ).all()
    }

    chunks_by_chapter: dict[str, list[ContentChunk]] = {}
    for chunk in db.scalars(
        select(ContentChunk)
        .where(ContentChunk.edition_id == edition.id)
        .order_by(ContentChunk.chunk_index.asc())
    ).all():
        chunks_by_chapter.setdefault(chunk.chapter_id, []).append(chunk)

    for chapter in edition.chapters:
        extracted = extract_concepts_from_text(
            f"{chapter.title}\n{chapter.content_text}",
            include_noun_phrases=include_noun_phrases,
        )
        chapter_chunks = chunks_by_chapter.get(chapter.id, [])
        for item in extracted:
            concept = existing_concepts.get(item.slug)
            if concept is None:
                curated = CURATED_BY_SLUG.get(item.slug)
                concept = Concept(
                    slug=item.slug,
                    canonical_name=item.canonical_name,
                    domain=item.domain,
                    description=item.description,
                    aliases=list(item.aliases),
                    validation_status="authoritative" if curated else "ai_suggested",
                )
                db.add(concept)
                db.flush()
                existing_concepts[item.slug] = concept

            key = (chapter.id, concept.id, item.extraction_method)
            if key in preserved_keys:
                continue

            matching_chunk_id = None
            needle = item.surface_form.lower()
            for chunk in chapter_chunks:
                if needle in chunk.content_text.lower():
                    matching_chunk_id = chunk.id
                    break
            if matching_chunk_id is None and chapter_chunks:
                matching_chunk_id = chapter_chunks[0].id

            db.add(
                EditionConcept(
                    edition_id=edition.id,
                    chapter_id=chapter.id,
                    chunk_id=matching_chunk_id,
                    concept_id=concept.id,
                    surface_form=item.surface_form,
                    source_span=item.source_span,
                    extraction_method=item.extraction_method,
                    model_version=CONCEPT_EXTRACTOR_VERSION,
                    confidence=item.confidence,
                    validation_status="ai_suggested",
                )
            )
            preserved_keys.add(key)

    record_audit_event(
        db,
        actor_id=actor_id,
        action="nlp.analyze_edition",
        resource_type="edition",
        resource_id=edition.id,
        trace_id=trace_id,
        details={
            "classifier_type": classifier_type,
            "include_noun_phrases": include_noun_phrases,
            "predicted_categories": [p.category_slug for p in predictions],
        },
    )
    db.commit()

    book_cats, ed_concepts = get_edition_analysis(db, edition.id)
    return edition, book_cats, ed_concepts


def get_edition_analysis(
    db: Session, edition_id: str
) -> tuple[list[BookCategory], list[EditionConcept]]:
    edition = db.get(Edition, edition_id)
    if edition is None:
        raise LookupError("Edition not found.")

    book_cats = list(
        db.scalars(
            select(BookCategory)
            .options(selectinload(BookCategory.category))
            .where(BookCategory.book_id == edition.book_id)
            .order_by(BookCategory.confidence.desc())
        ).all()
    )
    ed_concepts = list(
        db.scalars(
            select(EditionConcept)
            .options(selectinload(EditionConcept.concept))
            .where(EditionConcept.edition_id == edition_id)
            .order_by(EditionConcept.confidence.desc(), EditionConcept.created_at.asc())
        ).all()
    )
    return book_cats, ed_concepts


def run_and_store_evaluations(
    db: Session, *, seed: int = 42, actor_id: str | None = None
) -> list[NlpEvaluationRun]:
    """Execute classification and concept-extraction evaluations and record measured runs."""
    created: list[NlpEvaluationRun] = []

    for clf_res in evaluate_classifiers(seed=seed):
        row = NlpEvaluationRun(
            task_type="subject_classification",
            model_name=clf_res.model_name,
            model_version=clf_res.model_version,
            dataset_version=clf_res.dataset_version,
            split_strategy=clf_res.split_strategy,
            config=clf_res.config,
            metrics=clf_res.metrics,
            created_by_user_id=actor_id,
        )
        db.add(row)
        created.append(row)

    for concept_res in evaluate_concept_extraction():
        row = NlpEvaluationRun(
            task_type="concept_extraction",
            model_name=concept_res.model_name,
            model_version=concept_res.model_version,
            dataset_version=concept_res.dataset_version,
            split_strategy=concept_res.split_strategy,
            config=concept_res.config,
            metrics=concept_res.metrics,
            created_by_user_id=actor_id,
        )
        db.add(row)
        created.append(row)

    db.commit()
    for row in created:
        db.refresh(row)
    return created
