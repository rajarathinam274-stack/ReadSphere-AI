"""Searching Open Library, and adding what is found there to the catalogue as details only."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_trace_id, require_permission
from app.api.v1.books import _get_book_or_404, _serialize_book, add_authors
from app.core.rate_limit import RateLimiter
from app.database.session import get_db
from app.models.entities import Book, User
from app.schemas import AuthorIn, BookOut, OpenLibraryAdd, OpenLibraryBookOut, OpenLibraryPage
from app.services import open_library
from app.services.audit import record_audit_event

router = APIRouter(prefix="/open-library", tags=["open-library"])

# Everyone's searches reach Open Library from one address, so no one person may use it all up.
_search_limiter = RateLimiter(max_requests=30, window_seconds=60.0)


def _refused(exc: open_library.OpenLibraryError) -> HTTPException:
    missing = isinstance(exc, open_library.NotInOpenLibrary)
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND if missing else status.HTTP_502_BAD_GATEWAY,
        detail=str(exc),
    )


@router.get("/search", response_model=OpenLibraryPage)
def search_open_library(
    q: str = Query(min_length=2, max_length=200),
    page: int = Query(default=1, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OpenLibraryPage:
    if len(q.strip()) < 2:
        raise HTTPException(status_code=422, detail="Type at least two letters to search.")
    if not _search_limiter.allow(user.id):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="That is a lot of searches. Wait a minute and try again.",
            headers={"Retry-After": "60"},
        )
    try:
        found, total = open_library.search(q, page)
    except open_library.OpenLibraryError as exc:
        raise _refused(exc) from exc

    here = dict(
        db.execute(
            select(Book.open_library_id, Book.id).where(
                Book.open_library_id.in_([book.id for book in found]),
                Book.publication_status == "published",
            )
        ).all()
    )
    return OpenLibraryPage(
        items=[
            OpenLibraryBookOut(
                id=book.id,
                title=book.title,
                subtitle=book.subtitle,
                authors=book.authors,
                first_published=book.first_published,
                cover=book.cover,
                access=book.access,
                book_id=here.get(book.id),
            )
            for book in found
        ],
        total=total,
        page=page,
        has_more=page < 50 and page * open_library.PAGE_SIZE < total,
    )


@router.get("/covers/{cover_id}")
def open_library_cover(cover_id: int = Path(ge=1, le=2_000_000_000)) -> Response:
    """Covers come through this server, so Open Library is not told who is looking at what."""
    try:
        image = open_library.cover(cover_id)
    except open_library.OpenLibraryError as exc:
        raise _refused(exc) from exc
    return Response(
        image,
        media_type="image/jpeg",
        headers={
            "Cache-Control": "public, max-age=604800",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/books", response_model=BookOut, status_code=status.HTTP_201_CREATED)
def add_from_open_library(
    payload: OpenLibraryAdd,
    request: Request,
    response: Response,
    user: User = Depends(require_permission("catalogue:write")),
    db: Session = Depends(get_db),
) -> BookOut:
    """Add a book's details. There is nothing to read here until it gets an edition."""

    def existing() -> Book | None:
        return db.scalar(select(Book).where(Book.open_library_id == payload.id))

    book = existing()
    if book is None:
        try:
            found = open_library.find(payload.id)
            more = open_library.details(payload.id)
        except open_library.OpenLibraryError as exc:
            raise _refused(exc) from exc
        book = Book(
            title=found.title,
            subtitle=found.subtitle,
            description=more.description,
            language=found.language,
            subjects=more.subjects,
            publication_status="published",
            open_library_id=found.id,
            open_library_cover=found.cover,
            created_by_user_id=user.id,
        )
        db.add(book)
        try:
            db.flush()
        except IntegrityError:  # someone else added it a moment ago
            db.rollback()
            book = existing()
            if book is None:
                raise
        else:
            add_authors(db, book, [AuthorIn(name=name) for name in found.authors])
            record_audit_event(
                db,
                actor_id=user.id,
                action="books.create",
                resource_type="book",
                resource_id=book.id,
                trace_id=get_trace_id(request),
                details={"publication_status": "published", "open_library_id": found.id},
            )
            db.commit()
            return _serialize_book(_get_book_or_404(db, book.id))
    response.status_code = status.HTTP_200_OK
    return _serialize_book(_get_book_or_404(db, book.id))
