"""Content rights management routes (FR-008, FR-009, FR-073)."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_trace_id, require_permission
from app.database.session import get_db
from app.models.entities import ContentRights, User
from app.schemas import ContentRightsCreate, ContentRightsOut, ContentRightsUpdate
from app.services.audit import record_audit_event
from app.services.rights_policy import VerificationStatus

router = APIRouter(prefix="/content-rights", tags=["content-rights"])


@router.get("", response_model=list[ContentRightsOut])
def list_content_rights(
    _: User = Depends(require_permission("rights:manage")),
    db: Session = Depends(get_db),
) -> list[ContentRights]:
    return list(db.scalars(select(ContentRights).order_by(ContentRights.created_at.desc())).all())


@router.post("", response_model=ContentRightsOut, status_code=status.HTTP_201_CREATED)
def create_content_rights(
    payload: ContentRightsCreate,
    request: Request,
    user: User = Depends(require_permission("rights:manage")),
    db: Session = Depends(get_db),
) -> ContentRights:
    rights = ContentRights(
        source_name=payload.source_name.strip(),
        source_url=payload.source_url,
        copyright_owner=payload.copyright_owner,
        licence_name=payload.licence_name.strip(),
        licence_version=payload.licence_version,
        jurisdiction=payload.jurisdiction.strip().upper(),
        allow_metadata=payload.allow_metadata,
        allow_storage=payload.allow_storage,
        allow_local_processing=payload.allow_local_processing,
        allow_external_llm=payload.allow_external_llm,
        allow_derivatives=payload.allow_derivatives,
        allow_display=payload.allow_display,
        allow_redistribution=payload.allow_redistribution,
        allow_model_training=payload.allow_model_training,
        attribution_text=payload.attribution_text,
        evidence_notes=payload.evidence_notes,
        verification_status=VerificationStatus.PENDING.value,
    )
    db.add(rights)
    db.flush()

    record_audit_event(
        db,
        actor_id=user.id,
        action="rights.create",
        resource_type="content_rights",
        resource_id=rights.id,
        trace_id=get_trace_id(request),
        details={"licence_name": rights.licence_name, "jurisdiction": rights.jurisdiction},
    )
    db.commit()
    db.refresh(rights)
    return rights


@router.patch("/{rights_id}", response_model=ContentRightsOut)
def update_content_rights(
    rights_id: str,
    payload: ContentRightsUpdate,
    request: Request,
    user: User = Depends(require_permission("rights:manage")),
    db: Session = Depends(get_db),
) -> ContentRights:
    rights = db.get(ContentRights, rights_id)
    if rights is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Content rights record not found."
        )

    for field in (
        "allow_metadata",
        "allow_storage",
        "allow_local_processing",
        "allow_external_llm",
        "allow_derivatives",
        "allow_display",
        "allow_redistribution",
        "allow_model_training",
        "evidence_notes",
    ):
        value = getattr(payload, field)
        if value is not None:
            setattr(rights, field, value)

    if payload.verification_status is not None:
        rights.verification_status = payload.verification_status.value
        if payload.verification_status == VerificationStatus.VERIFIED:
            # Enforce provenance before granting display/storage rights: a record
            # cannot be marked verified without documented evidence. Fields may be
            # supplied in the same PATCH or already stored on the record.
            evidence = (rights.evidence_notes or "").strip()
            if not evidence:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "Setting verification_status to 'verified' requires non-empty "
                        "evidence_notes documenting the licence evidence (source URL, "
                        "licence terms, or grant reference)."
                    ),
                )
            rights.verified_by_user_id = user.id
            rights.verified_at = datetime.now(UTC)

    record_audit_event(
        db,
        actor_id=user.id,
        action="rights.update",
        resource_type="content_rights",
        resource_id=rights.id,
        trace_id=get_trace_id(request),
        details={"verification_status": rights.verification_status},
    )
    db.commit()
    db.refresh(rights)
    return rights
