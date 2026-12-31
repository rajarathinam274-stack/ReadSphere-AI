"""Book catalogue, editions, and rights-gated content endpoints (FR-006..FR-012)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user, get_optional_user, get_trace_id, require_permission
from app.database.session import get_db
from app.models.entities import Author, Book, BookAuthor, ContentRights, Edition, User
from app.schemas import (
    AuthorIn,
    BookCreate,
    BookListResponse,
    BookOut,
    BookUpdate,
    EditionCreate,
    EditionOut,
)
from app.security.rbac import has_permission
from app.services.audit import record_audit_event
from app.services.rights_policy import RightsOperation, evaluate_rights

router = APIRouter(prefix="/books", tags=["books"])


def _serialize_book(book: Book) -> BookOut:
    authors = [link.author for link in book.author_links]
    return BookOut(
        id=book.id,
        title=book.title,
        subtitle=book.subtitle,
        description=book.description,
        language=book.language,
        subjects=list(book.subjects or []),
        publication_status=book.publication_status,
        created_at=book.created_at,
        updated_at=book.updated_at,
        open_library_id=book.open_library_id,
        open_library_cover=book.open_library_cover,
        authors=authors,
        editions=book.editions,
    )


def _get_book_or_404(db: Session, book_id: str) -> Book:
    stmt = (
        select(Book)
        .options(
            selectinload(Book.author_links).selectinload(BookAuthor.author),
            selectinload(Book.editions).selectinload(Edition.rights),
        )
        .where(Book.id == book_id)
    )
    book = db.scalar(stmt)
    if book is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found.")
    return book


def _can_view_unpublished(user: User | None) -> bool:
    return user is not None and has_permission(user.role, "catalogue:read_unpublished")


@router.get("", response_model=BookListResponse)
def list_books(
    q: str | None = Query(default=None, max_length=200),
    language: str | None = Query(default=None, max_length=16),
    subject: str | None = Query(default=None, max_length=100),
    include_unpublished: bool = Query(default=False),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> BookListResponse:
    stmt = select(Book).options(
        selectinload(Book.author_links).selectinload(BookAuthor.author),
        selectinload(Book.editions).selectinload(Edition.rights),
    )

    if not (include_unpublished and _can_view_unpublished(user)):
        stmt = stmt.where(Book.publication_status == "published")

    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(or_(Book.title.ilike(pattern), Book.description.ilike(pattern)))
    if language:
        stmt = stmt.where(Book.language == language.strip().lower())

    rows = db.scalars(stmt.order_by(Book.created_at.desc(), Book.id)).all()
    if subject:
        target = subject.strip().lower()
        rows = [b for b in rows if any(target in s.lower() for s in (b.subjects or []))]

    total = len(rows)
    sliced = rows[offset : offset + limit]
    return BookListResponse(
        items=[_serialize_book(book) for book in sliced],
        total=total,
        limit=limit,
        offset=offset,
    )


def add_authors(db: Session, book: Book, authors: list[AuthorIn]) -> None:
    """Link a new book to its authors, reusing the ones already known by name."""
    for idx, author_in in enumerate(authors, start=1):
        author_name = author_in.name.strip()
        existing_author = db.scalar(
            select(Author).where(func.lower(Author.name) == author_name.lower())
        )
        if existing_author is None:
            existing_author = Author(
                name=author_name,
                biography=author_in.biography,
                external_id=author_in.external_id,
            )
            db.add(existing_author)
            db.flush()
        db.add(
            BookAuthor(
                book_id=book.id,
                author_id=existing_author.id,
                author_order=idx,
                role=author_in.role,
            )
        )


@router.post("", response_model=BookOut, status_code=status.HTTP_201_CREATED)
def create_book(
    payload: BookCreate,
    request: Request,
    user: User = Depends(require_permission("catalogue:write")),
    db: Session = Depends(get_db),
) -> BookOut:
    book = Book(
        title=payload.title.strip(),
        subtitle=payload.subtitle.strip() if payload.subtitle else None,
        description=payload.description.strip() if payload.description else None,
        language=payload.language.strip().lower(),
        subjects=[s.strip() for s in payload.subjects if s.strip()],
        publication_status=payload.publication_status,
        created_by_user_id=user.id,
    )
    db.add(book)
    db.flush()

    add_authors(db, book, payload.authors)
    record_audit_event(
        db,
        actor_id=user.id,
        action="books.create",
        resource_type="book",
        resource_id=book.id,
        trace_id=get_trace_id(request),
        details={"publication_status": book.publication_status},
    )
    db.commit()
    return _serialize_book(_get_book_or_404(db, book.id))


@router.get("/{book_id}", response_model=BookOut)
def get_book(
    book_id: str,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> BookOut:
    book = _get_book_or_404(db, book_id)
    if book.publication_status != "published" and not _can_view_unpublished(user):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found.")
    return _serialize_book(book)


@router.patch("/{book_id}", response_model=BookOut)
def update_book(
    book_id: str,
    payload: BookUpdate,
    request: Request,
    user: User = Depends(require_permission("catalogue:write")),
    db: Session = Depends(get_db),
) -> BookOut:
    book = _get_book_or_404(db, book_id)
    if payload.title is not None:
        book.title = payload.title.strip()
    if payload.subtitle is not None:
        book.subtitle = payload.subtitle.strip() or None
    if payload.description is not None:
        book.description = payload.description.strip() or None
    if payload.language is not None:
        book.language = payload.language.strip().lower()
    if payload.subjects is not None:
        book.subjects = [s.strip() for s in payload.subjects if s.strip()]
    if payload.publication_status is not None:
        book.publication_status = payload.publication_status

    record_audit_event(
        db,
        actor_id=user.id,
        action="books.update",
        resource_type="book",
        resource_id=book.id,
        trace_id=get_trace_id(request),
        details={"publication_status": book.publication_status},
    )
    db.commit()
    return _serialize_book(_get_book_or_404(db, book.id))


@router.post("/{book_id}/editions", response_model=EditionOut, status_code=status.HTTP_201_CREATED)
def create_edition(
    book_id: str,
    payload: EditionCreate,
    request: Request,
    user: User = Depends(require_permission("catalogue:write")),
    db: Session = Depends(get_db),
) -> Edition:
    book = _get_book_or_404(db, book_id)
    if payload.rights_id is not None and db.get(ContentRights, payload.rights_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Referenced content_rights record not found.",
        )

    edition = Edition(
        book_id=book.id,
        rights_id=payload.rights_id,
        isbn_10=payload.isbn_10,
        isbn_13=payload.isbn_13,
        publisher=payload.publisher,
        publication_date=payload.publication_date,
        edition_label=payload.edition_label,
        format_type=payload.format_type,
        access_expires_at=payload.access_expires_at,
    )
    db.add(edition)
    db.flush()

    record_audit_event(
        db,
        actor_id=user.id,
        action="editions.create",
        resource_type="edition",
        resource_id=edition.id,
        trace_id=get_trace_id(request),
        details={"book_id": book.id, "rights_id": payload.rights_id},
    )
    db.commit()
    db.refresh(edition)
    return edition


@router.get("/{book_id}/content")
def get_book_content_status(
    book_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Enforce publication status and verified display rights for full-text availability."""
    book = _get_book_or_404(db, book_id)
    if book.publication_status != "published" and not _can_view_unpublished(user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Book is not accessible.")

    displayable_editions = []
    for edition in book.editions:
        if edition.rights is None:
            continue
        decision = evaluate_rights(
            verification_status=edition.rights.verification_status,
            operation=RightsOperation.DISPLAY,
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
        if decision.allowed:
            displayable_editions.append(edition)

    if not displayable_editions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Full-text display is not permitted, rights are not yet verified, "
                "or access has expired for all editions of this book."
            ),
        )

    has_chapters = any(len(ed.chapters) > 0 for ed in displayable_editions)
    return {
        "book_id": book.id,
        "displayable_edition_ids": [ed.id for ed in displayable_editions],
        "full_text_available": has_chapters,
        "detail": (
            "Authorized chapter content available in reader."
            if has_chapters
            else "Rights verified for display; no chapters or uploaded files attached yet."
        ),
    }
