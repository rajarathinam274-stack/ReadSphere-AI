"""Rights-aware idempotent ingestion orchestrator (M3)."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.database.session import get_session_factory
from app.models.entities import Chapter, ContentChunk, Edition, EditionFile, IngestionJob
from app.services.audit import record_audit_event
from app.services.parsers import (
    FileValidationError,
    chunk_chapter_text,
    extract_epub_chapters,
    extract_pdf_chapters,
)
from app.services.rights_policy import RightsOperation, evaluate_rights
from app.services.storage import PrivateObjectStorage


class IngestionBlockedError(PermissionError):
    """Raised when rights policy blocks storage or local processing."""


def assert_edition_ingestion_rights(edition: Edition) -> None:
    """Ensure verified STORAGE and LOCAL_PROCESSING rights exist on the edition."""
    if edition.rights is None:
        raise IngestionBlockedError("Edition has no content_rights record attached.")

    for operation in (RightsOperation.STORAGE, RightsOperation.LOCAL_PROCESSING):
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
            raise IngestionBlockedError(decision.reason)


def notify_redis_queue(job_id: str, edition_id: str) -> bool:
    """Publish lightweight job event to Redis when reachable; non-fatal in offline dev."""
    try:
        import redis

        client = redis.Redis.from_url(get_settings().redis_url, socket_connect_timeout=0.5)
        client.lpush("readsphere:ingestion_jobs", f"{job_id}:{edition_id}")
        return True
    except Exception:
        return False


def execute_ingestion_job(
    db: Session,
    *,
    job_id: str,
    actor_id: str | None,
    trace_id: str | None = None,
    storage: PrivateObjectStorage | None = None,
) -> IngestionJob:
    """Run parsing and idempotent chapter/chunk persistence for a queued IngestionJob."""
    job = db.get(IngestionJob, job_id)
    if job is None:
        raise ValueError(f"IngestionJob {job_id} not found.")

    edition = db.scalar(
        select(Edition)
        .options(selectinload(Edition.rights), selectinload(Edition.book))
        .where(Edition.id == job.edition_id)
    )
    edition_file = db.get(EditionFile, job.edition_file_id) if job.edition_file_id else None
    if edition is None or edition_file is None:
        job.status = "failed"
        job.stage = "failed"
        job.error_message = "Associated edition or file record missing."
        job.completed_at = datetime.now(UTC)
        db.commit()
        return job

    job.attempts += 1
    job.status = "processing"
    job.stage = "rights_check"
    job.error_message = None
    db.flush()

    try:
        assert_edition_ingestion_rights(edition)
    except IngestionBlockedError as exc:
        job.status = "blocked"
        job.stage = "rights_check"
        job.error_message = str(exc)
        job.completed_at = datetime.now(UTC)
        record_audit_event(
            db,
            actor_id=actor_id,
            action="ingestion.blocked",
            resource_type="ingestion_job",
            resource_id=job.id,
            trace_id=trace_id,
            details={"edition_id": edition.id, "reason": str(exc)},
        )
        db.commit()
        db.refresh(job)
        return job

    store = storage or PrivateObjectStorage()
    settings = get_settings()

    try:
        job.stage = "text_extraction"
        db.flush()
        raw_bytes = store.read_bytes(edition_file.storage_key)

        if edition_file.file_format == "pdf":
            extracted_chapters, needs_ocr, parse_stats = extract_pdf_chapters(raw_bytes)
            edition_file.needs_ocr = needs_ocr
        elif edition_file.file_format == "epub":
            extracted_chapters, parse_stats = extract_epub_chapters(raw_bytes)
            edition_file.needs_ocr = False
        else:
            raise FileValidationError(f"Unsupported format: {edition_file.file_format}")

        job.stage = "chunking"
        db.flush()

        # Idempotent replace: remove previous ingested chunks/chapters for this edition cleanly.
        db.execute(delete(ContentChunk).where(ContentChunk.edition_id == edition.id))
        db.execute(delete(Chapter).where(Chapter.edition_id == edition.id))
        db.flush()

        chunk_counter = 0
        for item in extracted_chapters:
            chapter = Chapter(
                edition_id=edition.id,
                chapter_number=item.chapter_number,
                title=item.title,
                location_metadata=item.location_metadata,
                content_text=item.content_text,
                checksum=hashlib.sha256(item.content_text.encode("utf-8")).hexdigest(),
            )
            db.add(chapter)
            db.flush()

            slices = chunk_chapter_text(
                item.content_text,
                starting_index=chunk_counter,
                target_chars=settings.ingestion_chunk_target_chars,
                overlap_chars=settings.ingestion_chunk_overlap_chars,
            )
            for s in slices:
                db.add(
                    ContentChunk(
                        edition_id=edition.id,
                        chapter_id=chapter.id,
                        chunk_index=s.chunk_index,
                        content_text=s.content_text,
                        char_count=s.char_count,
                        token_estimate=s.token_estimate,
                        location_metadata={
                            **item.location_metadata,
                            "chapter_number": item.chapter_number,
                            "chapter_title": item.title,
                            "char_start": s.char_start,
                            "char_end": s.char_end,
                        },
                        checksum=s.checksum,
                    )
                )
            chunk_counter += len(slices)

        job.status = "succeeded"
        job.stage = "completed"
        job.completed_at = datetime.now(UTC)
        job.stats = {
            **parse_stats,
            "chapters_created": len(extracted_chapters),
            "chunks_created": chunk_counter,
            "needs_ocr": edition_file.needs_ocr,
            "file_checksum": edition_file.sha256_checksum,
        }
        record_audit_event(
            db,
            actor_id=actor_id,
            action="ingestion.succeeded",
            resource_type="ingestion_job",
            resource_id=job.id,
            trace_id=trace_id,
            details={
                "edition_id": edition.id,
                "chapters_created": len(extracted_chapters),
                "chunks_created": chunk_counter,
                "attempts": job.attempts,
            },
        )
        db.commit()
        db.refresh(job)
        return job
    except Exception as exc:
        db.rollback()
        failed_job = db.get(IngestionJob, job_id)
        if failed_job is not None:
            failed_job.attempts += 1 if failed_job.attempts == 0 else 0
            failed_job.status = "failed"
            failed_job.stage = "failed"
            failed_job.error_message = str(exc)
            failed_job.completed_at = datetime.now(UTC)
            record_audit_event(
                db,
                actor_id=actor_id,
                action="ingestion.failed",
                resource_type="ingestion_job",
                resource_id=failed_job.id,
                trace_id=trace_id,
                details={"edition_id": edition.id, "error": str(exc)},
            )
            db.commit()
            db.refresh(failed_job)
            return failed_job
        raise


def run_ingestion_job_background(
    job_id: str, actor_id: str | None, trace_id: str | None = None
) -> None:
    """BackgroundTask wrapper opening an isolated SQLAlchemy session."""
    session_factory = get_session_factory()
    db = session_factory()
    try:
        execute_ingestion_job(db, job_id=job_id, actor_id=actor_id, trace_id=trace_id)
    finally:
        db.close()
