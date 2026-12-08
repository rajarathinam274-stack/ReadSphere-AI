"""Content upload, validation, approval, removal, and ingestion job APIs (M3)."""

from __future__ import annotations

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user, get_trace_id, require_permission
from app.core.config import get_settings
from app.database.session import get_db
from app.models.entities import (
    Chapter,
    ContentChunk,
    Edition,
    EditionFile,
    IngestionJob,
    User,
)
from app.schemas import (
    ContentChunkOut,
    EditionFileOut,
    FileApprovalUpdate,
    IngestionJobOut,
    UploadIngestResponse,
)
from app.security.rbac import has_permission
from app.services.audit import record_audit_event
from app.services.ingestion import (
    IngestionBlockedError,
    assert_edition_ingestion_rights,
    execute_ingestion_job,
    notify_redis_queue,
    run_ingestion_job_background,
)
from app.services.parsers import FileValidationError, validate_upload_bytes
from app.services.rights_policy import RightsOperation, evaluate_rights
from app.services.storage import PrivateObjectStorage

router = APIRouter(tags=["ingestion"])


def _get_edition_with_rights(db: Session, edition_id: str) -> Edition:
    edition = db.scalar(
        select(Edition)
        .options(selectinload(Edition.rights), selectinload(Edition.book))
        .where(Edition.id == edition_id)
    )
    if edition is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Edition not found.")
    return edition


@router.post(
    "/editions/{edition_id}/upload",
    response_model=UploadIngestResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_edition_file(
    edition_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    process_immediately: bool = Form(default=True),
    user: User = Depends(require_permission("catalogue:write")),
    db: Session = Depends(get_db),
) -> UploadIngestResponse:
    """Upload a PDF/EPUB file to private storage, check rights, and run/queue ingestion."""
    edition = _get_edition_with_rights(db, edition_id)
    try:
        assert_edition_ingestion_rights(edition)
    except IngestionBlockedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    raw_bytes = await file.read()
    settings = get_settings()
    try:
        validated = validate_upload_bytes(
            filename=file.filename or "",
            declared_mime=file.content_type,
            data=raw_bytes,
            max_bytes=settings.max_upload_bytes,
        )
    except FileValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    # Idempotency / duplicate detection by edition_id + sha256_checksum
    idempotency_key = f"{edition.id}:{validated.sha256_checksum}"
    existing_file = db.scalar(
        select(EditionFile).where(
            EditionFile.edition_id == edition.id,
            EditionFile.sha256_checksum == validated.sha256_checksum,
        )
    )
    existing_job = db.scalar(
        select(IngestionJob).where(IngestionJob.idempotency_key == idempotency_key)
    )
    if existing_file is not None and existing_job is not None:
        return UploadIngestResponse(
            file=EditionFileOut.model_validate(existing_file),
            job=IngestionJobOut.model_validate(existing_job),
            deduplicated=True,
        )

    store = PrivateObjectStorage()
    storage_key = store.save_bytes(
        edition.id, validated.sha256_checksum, validated.file_format, raw_bytes
    )

    edition_file = existing_file or EditionFile(
        edition_id=edition.id,
        uploaded_by_user_id=user.id,
        original_filename=(file.filename or f"upload.{validated.file_format}")[:255],
        file_format=validated.file_format,
        mime_type=validated.mime_type,
        byte_size=validated.byte_size,
        sha256_checksum=validated.sha256_checksum,
        storage_key=storage_key,
        validation_status="validated",
        approval_status="approved",
        needs_ocr=False,
    )
    if existing_file is None:
        db.add(edition_file)
        db.flush()

    if edition.format_type == "digital":
        edition.format_type = validated.file_format

    job = existing_job or IngestionJob(
        edition_id=edition.id,
        edition_file_id=edition_file.id,
        triggered_by_user_id=user.id,
        idempotency_key=idempotency_key,
        status="queued",
        stage="queued",
        attempts=0,
        stats={},
    )
    if existing_job is None:
        db.add(job)
        db.flush()

    trace_id = get_trace_id(request)
    record_audit_event(
        db,
        actor_id=user.id,
        action="ingestion.upload",
        resource_type="edition_file",
        resource_id=edition_file.id,
        trace_id=trace_id,
        details={
            "edition_id": edition.id,
            "format": validated.file_format,
            "byte_size": validated.byte_size,
            "checksum": validated.sha256_checksum,
        },
    )
    db.commit()
    db.refresh(edition_file)
    db.refresh(job)

    if process_immediately:
        job = execute_ingestion_job(
            db, job_id=job.id, actor_id=user.id, trace_id=trace_id, storage=store
        )
        db.refresh(edition_file)
    else:
        notify_redis_queue(job.id, edition.id)
        background_tasks.add_task(run_ingestion_job_background, job.id, user.id, trace_id)

    return UploadIngestResponse(
        file=EditionFileOut.model_validate(edition_file),
        job=IngestionJobOut.model_validate(job),
        deduplicated=False,
    )


@router.get("/editions/{edition_id}/files", response_model=list[EditionFileOut])
def list_edition_files(
    edition_id: str,
    user: User = Depends(require_permission("catalogue:write")),
    db: Session = Depends(get_db),
) -> list[EditionFile]:
    _get_edition_with_rights(db, edition_id)
    return list(
        db.scalars(
            select(EditionFile)
            .where(EditionFile.edition_id == edition_id)
            .order_by(EditionFile.created_at.desc())
        ).all()
    )


@router.patch("/files/{file_id}/approval", response_model=EditionFileOut)
def update_file_approval(
    file_id: str,
    payload: FileApprovalUpdate,
    request: Request,
    user: User = Depends(require_permission("catalogue:write")),
    db: Session = Depends(get_db),
) -> EditionFile:
    edition_file = db.get(EditionFile, file_id)
    if edition_file is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")
    edition_file.approval_status = payload.approval_status
    record_audit_event(
        db,
        actor_id=user.id,
        action="files.approval_update",
        resource_type="edition_file",
        resource_id=edition_file.id,
        trace_id=get_trace_id(request),
        details={"approval_status": payload.approval_status},
    )
    db.commit()
    db.refresh(edition_file)
    return edition_file


@router.delete("/files/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_edition_file(
    file_id: str,
    request: Request,
    user: User = Depends(require_permission("catalogue:write")),
    db: Session = Depends(get_db),
) -> None:
    """Remove private stored file and purge ingested chunks/chapters (FR-010)."""
    edition_file = db.get(EditionFile, file_id)
    if edition_file is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")

    edition_id = edition_file.edition_id
    storage_key = edition_file.storage_key
    PrivateObjectStorage().delete_object(storage_key)

    db.execute(delete(ContentChunk).where(ContentChunk.edition_id == edition_id))
    db.execute(delete(Chapter).where(Chapter.edition_id == edition_id))
    db.delete(edition_file)
    record_audit_event(
        db,
        actor_id=user.id,
        action="files.delete",
        resource_type="edition_file",
        resource_id=file_id,
        trace_id=get_trace_id(request),
        details={"edition_id": edition_id},
    )
    db.commit()


@router.get("/editions/{edition_id}/ingestion-jobs", response_model=list[IngestionJobOut])
def list_ingestion_jobs(
    edition_id: str,
    user: User = Depends(require_permission("catalogue:write")),
    db: Session = Depends(get_db),
) -> list[IngestionJob]:
    _get_edition_with_rights(db, edition_id)
    return list(
        db.scalars(
            select(IngestionJob)
            .where(IngestionJob.edition_id == edition_id)
            .order_by(IngestionJob.created_at.desc())
        ).all()
    )


@router.get("/ingestion-jobs/{job_id}", response_model=IngestionJobOut)
def get_ingestion_job(
    job_id: str,
    user: User = Depends(require_permission("catalogue:write")),
    db: Session = Depends(get_db),
) -> IngestionJob:
    job = db.get(IngestionJob, job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Ingestion job not found."
        )
    return job


@router.post("/ingestion-jobs/{job_id}/retry", response_model=IngestionJobOut)
def retry_ingestion_job(
    job_id: str,
    request: Request,
    user: User = Depends(require_permission("catalogue:write")),
    db: Session = Depends(get_db),
) -> IngestionJob:
    """Idempotently re-run an ingestion job without creating duplicate chapters or chunks."""
    job = db.get(IngestionJob, job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Ingestion job not found."
        )
    return execute_ingestion_job(
        db,
        job_id=job.id,
        actor_id=user.id,
        trace_id=get_trace_id(request),
    )


@router.get("/editions/{edition_id}/chunks", response_model=list[ContentChunkOut])
def list_edition_chunks(
    edition_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ContentChunk]:
    """Return extracted text chunks for an authorized edition."""
    edition = _get_edition_with_rights(db, edition_id)
    can_unpublished = has_permission(user.role, "catalogue:read_unpublished")
    if edition.book.publication_status != "published" and not can_unpublished:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Book is not accessible.")
    if edition.rights is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No content rights record attached to this edition.",
        )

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
    if not decision.allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=decision.reason)

    return list(
        db.scalars(
            select(ContentChunk)
            .where(ContentChunk.edition_id == edition_id)
            .order_by(ContentChunk.chunk_index.asc())
        ).all()
    )
