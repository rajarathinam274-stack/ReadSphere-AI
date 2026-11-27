"""Content rights validation rules separating metadata from full-text operations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum


class VerificationStatus(StrEnum):
    PENDING = "pending"
    VERIFIED = "verified"
    RESTRICTED = "restricted"
    REVOKED = "revoked"


class RightsOperation(StrEnum):
    METADATA = "metadata"
    STORAGE = "storage"
    LOCAL_PROCESSING = "local_processing"
    EXTERNAL_LLM = "external_llm"
    DERIVATIVES = "derivatives"
    DISPLAY = "display"
    REDISTRIBUTION = "redistribution"
    MODEL_TRAINING = "model_training"


@dataclass(frozen=True)
class RightsDecision:
    allowed: bool
    reason: str


def evaluate_rights(
    *,
    verification_status: str,
    operation: RightsOperation,
    allow_metadata: bool,
    allow_storage: bool,
    allow_local_processing: bool,
    allow_external_llm: bool,
    allow_derivatives: bool,
    allow_display: bool,
    allow_redistribution: bool,
    allow_model_training: bool,
    access_expires_at: datetime | None = None,
    now: datetime | None = None,
) -> RightsDecision:
    """Evaluate whether a specific operation is permitted under a content_rights record."""
    if access_expires_at is not None and operation != RightsOperation.METADATA:
        current = now or datetime.now(UTC)
        expiry = (
            access_expires_at.replace(tzinfo=UTC)
            if access_expires_at.tzinfo is None
            else access_expires_at
        )
        if current >= expiry:
            return RightsDecision(False, "Edition access period has ended.")

    if verification_status in {VerificationStatus.RESTRICTED, VerificationStatus.REVOKED}:
        if (
            operation == RightsOperation.METADATA
            and allow_metadata
            and verification_status != VerificationStatus.REVOKED
        ):
            return RightsDecision(True, "Bibliographic metadata display permitted.")
        return RightsDecision(False, f"Content rights status is '{verification_status}'.")

    if operation == RightsOperation.METADATA:
        return (
            RightsDecision(True, "Metadata permission granted.")
            if allow_metadata
            else RightsDecision(False, "Metadata storage/display is not permitted.")
        )

    if verification_status != VerificationStatus.VERIFIED:
        return RightsDecision(
            False,
            (
                f"Operation '{operation.value}' requires verified rights status "
                f"(current: '{verification_status}')."
            ),
        )

    flag_map = {
        RightsOperation.STORAGE: allow_storage,
        RightsOperation.LOCAL_PROCESSING: allow_local_processing,
        RightsOperation.EXTERNAL_LLM: allow_external_llm,
        RightsOperation.DERIVATIVES: allow_derivatives,
        RightsOperation.DISPLAY: allow_display,
        RightsOperation.REDISTRIBUTION: allow_redistribution,
        RightsOperation.MODEL_TRAINING: allow_model_training,
    }
    permitted = flag_map[operation]
    if not permitted:
        return RightsDecision(False, f"Rights record forbids '{operation.value}'.")
    return RightsDecision(True, f"Operation '{operation.value}' permitted under verified rights.")
