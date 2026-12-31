"""Reader, chapters, in-book search, progress, bookmarks, highlights, and private notes (M2)."""

from __future__ import annotations

import hashlib

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user, get_trace_id, require_permission
from app.database.session import get_db
from app.models.entities import (
    Book,
    BookAuthor,
    Bookmark,
    Chapter,
    Edition,
    Highlight,
    ReadingNote,
    ReadingProgress,
    User,
)
from app.schemas import (
    AnnotatedBookOut,
    AnnotationsOut,
    BookmarkCreate,
    BookmarkOut,
    ChapterCreate,
    ChapterOut,
    HighlightCreate,
    HighlightOut,
    InBookSearchHit,
    InBookSearchResponse,
    ReaderResponse,
    ReadingNoteCreate,
    ReadingNoteOut,
    ReadingNoteUpdate,
    ReadingProgressOut,
    ReadingProgressUpdate,
)
from app.security.rbac import has_permission
from app.services.audit import record_audit_event
from app.services.rights_policy import RightsOperation, evaluate_rights

router = APIRouter(tags=["reader"])


def _load_authorized_edition(
    db: Session,
    edition_id: str,
    user: User,
    operation: RightsOperation = RightsOperation.DISPLAY,
) -> Edition:
    stmt = (
        select(Edition)
        .options(
            selectinload(Edition.book),
            selectinload(Edition.rights),
            selectinload(Edition.chapters),
            selectinload(Edition.files),
        )
        .where(Edition.id == edition_id)
    )
    edition = db.scalar(stmt)
    if edition is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Edition not found.")
    _check_access(edition, user, operation)
    return edition


def _check_access(edition: Edition, user: User, operation: RightsOperation) -> None:
    """Refuse unless the book's status, rights and files allow this use of it."""
    can_unpublished = has_permission(user.role, "catalogue:read_unpublished")
    if edition.book.publication_status != "published" and not can_unpublished:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Book is currently '{edition.book.publication_status}' and unavailable to read."
            ),
        )

    if edition.rights is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No content rights record attached to this edition.",
        )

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
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=decision.reason)

    if (
        operation == RightsOperation.DISPLAY
        and edition.files
        and not any(f.approval_status == "approved" for f in edition.files)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Uploaded files for this edition are pending review or restricted.",
        )


@router.post(
    "/editions/{edition_id}/chapters",
    response_model=ChapterOut,
    status_code=status.HTTP_201_CREATED,
)
def add_edition_chapter(
    edition_id: str,
    payload: ChapterCreate,
    request: Request,
    user: User = Depends(require_permission("catalogue:write")),
    db: Session = Depends(get_db),
) -> Chapter:
    """Attach authorized chapter text to an edition after checking verified storage rights."""
    edition = _load_authorized_edition(db, edition_id, user, operation=RightsOperation.STORAGE)
    existing = db.scalar(
        select(Chapter).where(
            Chapter.edition_id == edition.id,
            Chapter.chapter_number == payload.chapter_number,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Chapter {payload.chapter_number} already exists for this edition.",
        )

    text = payload.content_text.strip()
    chapter = Chapter(
        edition_id=edition.id,
        chapter_number=payload.chapter_number,
        title=payload.title.strip(),
        location_metadata=payload.location_metadata,
        content_text=text,
        checksum=hashlib.sha256(text.encode("utf-8")).hexdigest(),
    )
    db.add(chapter)
    db.flush()

    record_audit_event(
        db,
        actor_id=user.id,
        action="chapters.create",
        resource_type="chapter",
        resource_id=chapter.id,
        trace_id=get_trace_id(request),
        details={"edition_id": edition.id, "chapter_number": chapter.chapter_number},
    )
    db.commit()
    db.refresh(chapter)
    return chapter


@router.get("/editions/{edition_id}/reader", response_model=ReaderResponse)
def open_reader(
    edition_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReaderResponse:
    """Return authorized chapters and the current user's private reading state (FR-013..FR-018)."""
    edition = _load_authorized_edition(db, edition_id, user, operation=RightsOperation.DISPLAY)

    progress = db.get(ReadingProgress, (user.id, edition.id))
    bookmarks = list(
        db.scalars(
            select(Bookmark)
            .where(Bookmark.user_id == user.id, Bookmark.edition_id == edition.id)
            .order_by(Bookmark.created_at.desc())
        ).all()
    )
    highlights = list(
        db.scalars(
            select(Highlight)
            .where(Highlight.user_id == user.id, Highlight.edition_id == edition.id)
            .order_by(Highlight.created_at.desc())
        ).all()
    )
    notes = list(
        db.scalars(
            select(ReadingNote)
            .where(ReadingNote.user_id == user.id, ReadingNote.edition_id == edition.id)
            .order_by(ReadingNote.created_at.desc())
        ).all()
    )

    return ReaderResponse(
        book_id=edition.book_id,
        book_title=edition.book.title,
        edition_id=edition.id,
        edition_label=edition.edition_label,
        format_type=edition.format_type,
        attribution_text=edition.rights.attribution_text if edition.rights else None,
        chapters=edition.chapters,
        reading_progress=progress,
        bookmarks=bookmarks,
        highlights=highlights,
        notes=notes,
    )


@router.get("/editions/{edition_id}/search", response_model=InBookSearchResponse)
def search_within_edition(
    edition_id: str,
    q: str = Query(min_length=1, max_length=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InBookSearchResponse:
    """Search within an authorized edition's chapters (FR-017)."""
    edition = _load_authorized_edition(db, edition_id, user, operation=RightsOperation.DISPLAY)
    needle = q.strip().lower()
    hits: list[InBookSearchHit] = []

    for ch in edition.chapters:
        haystack = f"{ch.title}\n{ch.content_text}"
        idx = haystack.lower().find(needle)
        if idx == -1:
            continue
        start = max(0, idx - 60)
        end = min(len(haystack), idx + len(needle) + 100)
        snippet = haystack[start:end].replace("\n", " ").strip()
        if start > 0:
            snippet = f"...{snippet}"
        if end < len(haystack):
            snippet = f"{snippet}..."
        hits.append(
            InBookSearchHit(
                chapter_id=ch.id,
                chapter_number=ch.chapter_number,
                chapter_title=ch.title,
                location=f"chapter:{ch.chapter_number}",
                snippet=snippet,
            )
        )

    return InBookSearchResponse(
        edition_id=edition.id,
        query=q.strip(),
        total_hits=len(hits),
        hits=hits,
    )


@router.get("/reading-progress", response_model=list[ReadingProgressOut])
def list_my_reading_progress(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ReadingProgress]:
    return list(
        db.scalars(
            select(ReadingProgress)
            .where(ReadingProgress.user_id == user.id)
            .order_by(ReadingProgress.updated_at.desc())
        ).all()
    )


@router.put("/reading-progress/{edition_id}", response_model=ReadingProgressOut)
def upsert_reading_progress(
    edition_id: str,
    payload: ReadingProgressUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReadingProgress:
    _load_authorized_edition(db, edition_id, user, operation=RightsOperation.DISPLAY)
    record = db.get(ReadingProgress, (user.id, edition_id))
    if record is None:
        record = ReadingProgress(
            user_id=user.id,
            edition_id=edition_id,
            location=payload.location.strip(),
            progress=payload.progress,
        )
        db.add(record)
    else:
        record.location = payload.location.strip()
        record.progress = payload.progress

    db.commit()
    db.refresh(record)
    return record


@router.get("/annotations", response_model=AnnotationsOut)
def list_my_annotations(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnnotationsOut:
    """Everything the reader has marked or written, with the names of the books it is in."""
    bookmarks = list_bookmarks(edition_id=None, user=user, db=db)
    highlights = list_highlights(edition_id=None, user=user, db=db)
    notes = list_notes(edition_id=None, user=user, db=db)
    editions = db.scalars(
        select(Edition)
        .where(Edition.id.in_({a.edition_id for a in [*bookmarks, *highlights, *notes]}))
        .options(
            selectinload(Edition.book)
            .selectinload(Book.author_links)
            .selectinload(BookAuthor.author),
            selectinload(Edition.rights),
            selectinload(Edition.files),
        )
    ).all()

    books: list[AnnotatedBookOut] = []
    for edition in editions:
        reason = None
        try:
            _check_access(edition, user, RightsOperation.DISPLAY)
        except HTTPException as exc:
            reason = str(exc.detail)
        books.append(
            AnnotatedBookOut(
                edition_id=edition.id,
                book_id=edition.book_id,
                title=edition.book.title,
                authors=[link.author.name for link in edition.book.author_links],
                edition_label=edition.edition_label,
                unavailable_reason=reason,
            )
        )
    return AnnotationsOut(books=books, bookmarks=bookmarks, highlights=highlights, notes=notes)


@router.get("/bookmarks", response_model=list[BookmarkOut])
def list_bookmarks(
    edition_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Bookmark]:
    stmt = select(Bookmark).where(Bookmark.user_id == user.id)
    if edition_id:
        stmt = stmt.where(Bookmark.edition_id == edition_id)
    return list(db.scalars(stmt.order_by(Bookmark.created_at.desc())).all())


@router.post("/bookmarks", response_model=BookmarkOut, status_code=status.HTTP_201_CREATED)
def create_bookmark(
    payload: BookmarkCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Bookmark:
    _load_authorized_edition(db, payload.edition_id, user, operation=RightsOperation.DISPLAY)
    bookmark = Bookmark(
        user_id=user.id,
        edition_id=payload.edition_id,
        location=payload.location.strip(),
        label=payload.label.strip() if payload.label else None,
    )
    db.add(bookmark)
    db.commit()
    db.refresh(bookmark)
    return bookmark


@router.delete("/bookmarks/{bookmark_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_bookmark(
    bookmark_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    bookmark = db.get(Bookmark, bookmark_id)
    if bookmark is None or bookmark.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bookmark not found.")
    db.delete(bookmark)
    db.commit()


@router.get("/highlights", response_model=list[HighlightOut])
def list_highlights(
    edition_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Highlight]:
    stmt = select(Highlight).where(Highlight.user_id == user.id)
    if edition_id:
        stmt = stmt.where(Highlight.edition_id == edition_id)
    return list(db.scalars(stmt.order_by(Highlight.created_at.desc())).all())


@router.post("/highlights", response_model=HighlightOut, status_code=status.HTTP_201_CREATED)
def create_highlight(
    payload: HighlightCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Highlight:
    _load_authorized_edition(db, payload.edition_id, user, operation=RightsOperation.DISPLAY)
    highlight = Highlight(
        user_id=user.id,
        edition_id=payload.edition_id,
        location=payload.location.strip(),
        selected_text=payload.selected_text.strip(),
        color=payload.color,
    )
    db.add(highlight)
    db.commit()
    db.refresh(highlight)
    return highlight


@router.delete("/highlights/{highlight_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_highlight(
    highlight_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    highlight = db.get(Highlight, highlight_id)
    if highlight is None or highlight.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Highlight not found.")
    db.delete(highlight)
    db.commit()


@router.get("/notes", response_model=list[ReadingNoteOut])
def list_notes(
    edition_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ReadingNote]:
    stmt = select(ReadingNote).where(ReadingNote.user_id == user.id)
    if edition_id:
        stmt = stmt.where(ReadingNote.edition_id == edition_id)
    return list(db.scalars(stmt.order_by(ReadingNote.created_at.desc())).all())


@router.post("/notes", response_model=ReadingNoteOut, status_code=status.HTTP_201_CREATED)
def create_note(
    payload: ReadingNoteCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReadingNote:
    _load_authorized_edition(db, payload.edition_id, user, operation=RightsOperation.DISPLAY)
    note = ReadingNote(
        user_id=user.id,
        edition_id=payload.edition_id,
        location=payload.location.strip(),
        content=payload.content.strip(),
        visibility=payload.visibility,
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


@router.patch("/notes/{note_id}", response_model=ReadingNoteOut)
def update_note(
    note_id: str,
    payload: ReadingNoteUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReadingNote:
    note = db.get(ReadingNote, note_id)
    if note is None or note.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found.")
    if payload.content is not None:
        note.content = payload.content.strip()
    if payload.location is not None:
        note.location = payload.location.strip()
    db.commit()
    db.refresh(note)
    return note


@router.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(
    note_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    note = db.get(ReadingNote, note_id)
    if note is None or note.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found.")
    db.delete(note)
    db.commit()


@router.post("/editions/{edition_id}/epub", status_code=status.HTTP_201_CREATED)
async def import_epub(
    edition_id: str,
    request: Request,
    user: User = Depends(require_permission("catalogue:write")),
    db: Session = Depends(get_db),
) -> dict:
    """Import an EPUB's text into an empty edition after rights checks."""
    from app.services.epub import MAX_UPLOAD, EpubError, parse_epub

    edition = _load_authorized_edition(db, edition_id, user, operation=RightsOperation.STORAGE)
    _load_authorized_edition(db, edition_id, user, operation=RightsOperation.LOCAL_PROCESSING)
    if edition.chapters:
        raise HTTPException(
            status_code=409, detail="Edition already has chapters; import into an empty edition."
        )
    content = bytearray()
    async for chunk in request.stream():
        content.extend(chunk)
        if len(content) > MAX_UPLOAD:
            raise HTTPException(status_code=413, detail="EPUB exceeds the 20 MB upload limit.")
    try:
        chapters = parse_epub(bytes(content))
    except EpubError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    for number, (title, text) in enumerate(chapters, 1):
        db.add(
            Chapter(
                edition_id=edition.id,
                chapter_number=number,
                title=title,
                location_metadata={},
                content_text=text,
                checksum=hashlib.sha256(text.encode("utf-8")).hexdigest(),
            )
        )
    record_audit_event(
        db,
        actor_id=user.id,
        action="epub.import",
        resource_type="edition",
        resource_id=edition.id,
        trace_id=get_trace_id(request),
        details={"chapter_count": len(chapters)},
    )
    db.commit()
    return {"edition_id": edition.id, "chapter_count": len(chapters)}
