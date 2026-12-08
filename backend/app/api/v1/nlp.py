"""NLP taxonomy, classification, concept extraction, review, and evaluation routes (M4)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user, get_trace_id, require_permission
from app.database.session import get_db
from app.models.entities import (
    BookCategory,
    Concept,
    Edition,
    EditionConcept,
    NlpEvaluationRun,
    User,
)
from app.schemas import (
    BookCategoryOut,
    CategoryOut,
    ConceptOut,
    EditionConceptOut,
    EditionConceptReviewUpdate,
    EditionNlpAnalysisResponse,
    NlpAnalyzeRequest,
    NlpEvaluateRequest,
    NlpEvaluationRunOut,
)
from app.security.rbac import has_permission
from app.services.audit import record_audit_event
from app.services.nlp_pipeline import (
    NlpProcessingBlockedError,
    analyze_edition,
    assert_edition_nlp_rights,
    get_edition_analysis,
    run_and_store_evaluations,
)
from app.services.rights_policy import RightsOperation
from app.services.taxonomy import ensure_taxonomy_seeded

router = APIRouter(tags=["nlp"])


def _serialize_book_category(item: BookCategory) -> BookCategoryOut:
    return BookCategoryOut(
        id=item.id,
        book_id=item.book_id,
        category_id=item.category_id,
        category_slug=item.category.slug,
        category_name=item.category.name,
        source=item.source,
        confidence=item.confidence,
        validation_status=item.validation_status,
        model_version=item.model_version,
    )


def _serialize_edition_concept(item: EditionConcept) -> EditionConceptOut:
    return EditionConceptOut(
        id=item.id,
        edition_id=item.edition_id,
        chapter_id=item.chapter_id,
        chunk_id=item.chunk_id,
        concept_id=item.concept_id,
        canonical_name=item.concept.canonical_name,
        domain=item.concept.domain,
        surface_form=item.surface_form,
        source_span=item.source_span,
        extraction_method=item.extraction_method,
        model_version=item.model_version,
        confidence=item.confidence,
        validation_status=item.validation_status,
        created_at=item.created_at,
    )


@router.get("/nlp/taxonomy", response_model=list[CategoryOut])
def list_taxonomy_categories(db: Session = Depends(get_db)) -> list[CategoryOut]:
    categories = ensure_taxonomy_seeded(db)
    db.commit()
    ordered = sorted(categories.values(), key=lambda x: x.name)
    return [CategoryOut.model_validate(c) for c in ordered]


@router.get("/nlp/concepts", response_model=list[ConceptOut])
def list_concepts(
    q: str | None = Query(default=None, max_length=120),
    domain: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
) -> list[Concept]:
    stmt = select(Concept).order_by(Concept.canonical_name.asc())
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(Concept.canonical_name.ilike(pattern))
    if domain:
        stmt = stmt.where(Concept.domain == domain.strip())
    return list(db.scalars(stmt).all())


@router.post("/editions/{edition_id}/analyze", response_model=EditionNlpAnalysisResponse)
def analyze_edition_nlp(
    edition_id: str,
    payload: NlpAnalyzeRequest,
    request: Request,
    user: User = Depends(require_permission("catalogue:write")),
    db: Session = Depends(get_db),
) -> EditionNlpAnalysisResponse:
    """Classify book subjects and extract concepts with provenance for an authorized edition."""
    try:
        edition, cats, concepts = analyze_edition(
            db,
            edition_id=edition_id,
            classifier_type=payload.classifier_type,
            include_noun_phrases=payload.include_noun_phrases,
            actor_id=user.id,
            trace_id=get_trace_id(request),
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except NlpProcessingBlockedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    return EditionNlpAnalysisResponse(
        edition_id=edition.id,
        book_id=edition.book_id,
        categories=[_serialize_book_category(c) for c in cats],
        concepts=[_serialize_edition_concept(item) for item in concepts],
    )


@router.get("/editions/{edition_id}/analysis", response_model=EditionNlpAnalysisResponse)
def get_edition_nlp_analysis(
    edition_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EditionNlpAnalysisResponse:
    """Return subject classifications and extracted concepts for an authorized edition."""
    edition = db.scalar(
        select(Edition)
        .options(selectinload(Edition.book), selectinload(Edition.rights))
        .where(Edition.id == edition_id)
    )
    if edition is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Edition not found.")

    can_unpublished = has_permission(user.role, "catalogue:read_unpublished")
    if edition.book.publication_status != "published" and not can_unpublished:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Book is not accessible.")

    try:
        assert_edition_nlp_rights(edition, RightsOperation.DISPLAY)
    except NlpProcessingBlockedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    cats, concepts = get_edition_analysis(db, edition.id)
    return EditionNlpAnalysisResponse(
        edition_id=edition.id,
        book_id=edition.book_id,
        categories=[_serialize_book_category(c) for c in cats],
        concepts=[_serialize_edition_concept(item) for item in concepts],
    )


@router.patch("/edition-concepts/{link_id}", response_model=EditionConceptOut)
def review_edition_concept(
    link_id: str,
    payload: EditionConceptReviewUpdate,
    request: Request,
    user: User = Depends(require_permission("catalogue:write")),
    db: Session = Depends(get_db),
) -> EditionConceptOut:
    """Review an AI-suggested concept link to mark it human_reviewed or rejected."""
    link = db.scalar(
        select(EditionConcept)
        .options(selectinload(EditionConcept.concept))
        .where(EditionConcept.id == link_id)
    )
    if link is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Edition concept link not found."
        )

    link.validation_status = payload.validation_status
    record_audit_event(
        db,
        actor_id=user.id,
        action="nlp.review_concept",
        resource_type="edition_concept",
        resource_id=link.id,
        trace_id=get_trace_id(request),
        details={"validation_status": payload.validation_status},
    )
    db.commit()
    db.refresh(link)
    return _serialize_edition_concept(link)


@router.post("/nlp/evaluate", response_model=list[NlpEvaluationRunOut])
def run_nlp_evaluation(
    payload: NlpEvaluateRequest,
    user: User = Depends(require_permission("catalogue:write")),
    db: Session = Depends(get_db),
) -> list[NlpEvaluationRun]:
    """Run deterministic TF-IDF classification & concept-extraction benchmarks and store results."""
    return run_and_store_evaluations(db, seed=payload.seed, actor_id=user.id)


@router.get("/nlp/evaluations", response_model=list[NlpEvaluationRunOut])
def list_nlp_evaluations(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[NlpEvaluationRun]:
    return list(
        db.scalars(
            select(NlpEvaluationRun).order_by(NlpEvaluationRun.created_at.desc()).limit(20)
        ).all()
    )
