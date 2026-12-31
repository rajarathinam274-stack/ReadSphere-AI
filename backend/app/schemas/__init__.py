"""Pydantic request and response contracts for ReadSphere AI v1."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.security.rbac import UserRole
from app.services.rights_policy import VerificationStatus


class UserPreferencesSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    preferred_language: str = Field(default="en", min_length=2, max_length=16)
    interested_subjects: list[str] = Field(default_factory=list)
    reading_goal: str | None = Field(default=None, max_length=255)


class RegisterRequest(BaseModel):
    email: EmailStr
    display_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_at: datetime


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    display_name: str
    role: UserRole
    status: str
    created_at: datetime
    preferences: UserPreferencesSchema | None = None


class UserUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=120)
    preferred_language: str | None = Field(default=None, min_length=2, max_length=16)
    interested_subjects: list[str] | None = None
    reading_goal: str | None = Field(default=None, max_length=255)


class RoleUpdateRequest(BaseModel):
    role: UserRole


class AuthorIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    biography: str | None = None
    external_id: str | None = Field(default=None, max_length=120)
    role: str = Field(default="author", max_length=64)


class AuthorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    biography: str | None = None
    external_id: str | None = None


class ContentRightsCreate(BaseModel):
    source_name: str = Field(min_length=2, max_length=200)
    source_url: str | None = Field(default=None, max_length=1000)
    copyright_owner: str | None = Field(default=None, max_length=255)
    licence_name: str = Field(min_length=2, max_length=120)
    licence_version: str | None = Field(default=None, max_length=64)
    jurisdiction: str = Field(min_length=2, max_length=64)
    allow_metadata: bool = True
    allow_storage: bool = False
    allow_local_processing: bool = False
    allow_external_llm: bool = False
    allow_derivatives: bool = False
    allow_display: bool = False
    allow_redistribution: bool = False
    allow_model_training: bool = False
    attribution_text: str | None = None
    evidence_notes: str | None = None


class ContentRightsUpdate(BaseModel):
    verification_status: VerificationStatus | None = None
    allow_metadata: bool | None = None
    allow_storage: bool | None = None
    allow_local_processing: bool | None = None
    allow_external_llm: bool | None = None
    allow_derivatives: bool | None = None
    allow_display: bool | None = None
    allow_redistribution: bool | None = None
    allow_model_training: bool | None = None
    evidence_notes: str | None = None


class ContentRightsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    source_name: str
    source_url: str | None
    copyright_owner: str | None
    licence_name: str
    licence_version: str | None
    jurisdiction: str
    allow_metadata: bool
    allow_storage: bool
    allow_local_processing: bool
    allow_external_llm: bool
    allow_derivatives: bool
    allow_display: bool
    allow_redistribution: bool
    allow_model_training: bool
    attribution_text: str | None
    evidence_notes: str | None
    verification_status: str
    verified_at: datetime | None
    created_at: datetime


class ContentRightsSummaryOut(BaseModel):
    """Public-safe rights summary embedded in catalogue/edition responses.

    Deliberately omits internal licensing material (source_url,
    copyright_owner, evidence_notes, verified_by, per-operation flags) so the
    anonymous catalogue cannot leak negotiation details. Internal-only
    operations expose full records via the rights:manage endpoints.
    """

    model_config = ConfigDict(from_attributes=True)

    licence_name: str
    licence_version: str | None = None
    jurisdiction: str
    attribution_text: str | None = None
    verification_status: str


class EditionCreate(BaseModel):
    rights_id: str | None = None
    isbn_10: str | None = Field(default=None, max_length=20)
    isbn_13: str | None = Field(default=None, max_length=20)
    publisher: str | None = Field(default=None, max_length=200)
    publication_date: date | None = None
    edition_label: str | None = Field(default=None, max_length=120)
    format_type: Literal["digital", "pdf", "epub", "print"] = "digital"
    access_expires_at: datetime | None = None


class EditionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    book_id: str
    rights_id: str | None
    isbn_10: str | None
    isbn_13: str | None
    publisher: str | None
    publication_date: date | None
    edition_label: str | None
    format_type: str
    access_expires_at: datetime | None = None
    rights: ContentRightsSummaryOut | None = None


class BookCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    subtitle: str | None = Field(default=None, max_length=300)
    description: str | None = None
    language: str = Field(default="en", min_length=2, max_length=16)
    subjects: list[str] = Field(default_factory=list)
    publication_status: Literal["draft", "published", "restricted", "unpublished"] = "draft"
    authors: list[AuthorIn] = Field(default_factory=list)


class BookUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    subtitle: str | None = Field(default=None, max_length=300)
    description: str | None = None
    language: str | None = Field(default=None, min_length=2, max_length=16)
    subjects: list[str] | None = None
    publication_status: Literal["draft", "published", "restricted", "unpublished"] | None = None


class BookOut(BaseModel):
    id: str
    title: str
    subtitle: str | None
    description: str | None
    language: str
    subjects: list[str]
    publication_status: str
    created_at: datetime
    updated_at: datetime
    open_library_id: str | None = None
    open_library_cover: int | None = None
    authors: list[AuthorOut]
    editions: list[EditionOut]


class OpenLibraryBookOut(BaseModel):
    id: str
    title: str
    subtitle: str | None
    authors: list[str]
    first_published: int | None
    cover: int | None
    access: Literal["free", "borrow", "none"]
    book_id: str | None  # this library's own record of the book, when it has one


class OpenLibraryPage(BaseModel):
    items: list[OpenLibraryBookOut]
    total: int
    page: int
    has_more: bool


class OpenLibraryAdd(BaseModel):
    id: str = Field(pattern=r"^OL\d{1,12}W$")


class BookListResponse(BaseModel):
    items: list[BookOut]
    total: int
    limit: int
    offset: int


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    actor_id: str | None
    action: str
    resource_type: str
    resource_id: str | None
    trace_id: str | None
    details: dict
    created_at: datetime


class ChapterCreate(BaseModel):
    chapter_number: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=300)
    content_text: str = Field(min_length=1)
    location_metadata: dict = Field(default_factory=dict)


class ChapterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    edition_id: str
    chapter_number: int
    title: str
    location_metadata: dict
    content_text: str
    checksum: str
    created_at: datetime


class ReadingProgressUpdate(BaseModel):
    location: str = Field(min_length=1, max_length=255)
    progress: float = Field(ge=0.0, le=100.0)


class ReadingProgressOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: str
    edition_id: str
    location: str
    progress: float
    updated_at: datetime


class BookmarkCreate(BaseModel):
    edition_id: str
    location: str = Field(min_length=1, max_length=255)
    label: str | None = Field(default=None, max_length=200)


class BookmarkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    edition_id: str
    location: str
    label: str | None
    created_at: datetime


class HighlightCreate(BaseModel):
    edition_id: str
    location: str = Field(min_length=1, max_length=255)
    selected_text: str = Field(min_length=1, max_length=4000)
    color: Literal["amber", "emerald", "sky", "rose"] = "amber"


class HighlightOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    edition_id: str
    location: str
    selected_text: str
    color: str
    created_at: datetime


# Trimmed before it is measured, so a note cannot be saved as nothing but spaces.
NoteText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]


class ReadingNoteCreate(BaseModel):
    edition_id: str
    location: str = Field(min_length=1, max_length=255)
    content: NoteText
    visibility: Literal["private"] = "private"


class ReadingNoteUpdate(BaseModel):
    content: NoteText | None = None
    location: str | None = Field(default=None, min_length=1, max_length=255)


class ReadingNoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    edition_id: str
    location: str
    content: str
    visibility: str
    created_at: datetime
    updated_at: datetime


class AnnotatedBookOut(BaseModel):
    edition_id: str
    book_id: str
    title: str
    authors: list[str]
    edition_label: str | None
    # Why the book cannot be opened now, when it cannot. The annotations are still the reader's.
    unavailable_reason: str | None


class AnnotationsOut(BaseModel):
    books: list[AnnotatedBookOut]
    bookmarks: list[BookmarkOut]
    highlights: list[HighlightOut]
    notes: list[ReadingNoteOut]


class ReaderResponse(BaseModel):
    book_id: str
    book_title: str
    edition_id: str
    edition_label: str | None
    format_type: str
    attribution_text: str | None
    chapters: list[ChapterOut]
    reading_progress: ReadingProgressOut | None
    bookmarks: list[BookmarkOut]
    highlights: list[HighlightOut]
    notes: list[ReadingNoteOut]


class InBookSearchHit(BaseModel):
    chapter_id: str
    chapter_number: int
    chapter_title: str
    location: str
    snippet: str


class InBookSearchResponse(BaseModel):
    edition_id: str
    query: str
    total_hits: int
    hits: list[InBookSearchHit]


class EditionFileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    edition_id: str
    original_filename: str
    file_format: str
    mime_type: str
    byte_size: int
    sha256_checksum: str
    validation_status: str
    approval_status: str
    needs_ocr: bool
    created_at: datetime


class ContentChunkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    edition_id: str
    chapter_id: str
    chunk_index: int
    content_text: str
    char_count: int
    token_estimate: int
    location_metadata: dict
    checksum: str
    created_at: datetime


class IngestionJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    edition_id: str
    edition_file_id: str | None
    idempotency_key: str
    status: str
    stage: str
    attempts: int
    error_message: str | None
    stats: dict
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


class UploadIngestResponse(BaseModel):
    file: EditionFileOut
    job: IngestionJobOut
    deduplicated: bool = False


class FileApprovalUpdate(BaseModel):
    approval_status: Literal["approved", "pending_review", "restricted"]


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    slug: str
    name: str
    parent_id: str | None = None
    description: str | None = None


class BookCategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    book_id: str
    category_id: str
    category_slug: str
    category_name: str
    source: str
    confidence: float
    validation_status: str
    model_version: str


class ConceptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    slug: str
    canonical_name: str
    domain: str
    description: str | None = None
    aliases: list[str]
    validation_status: str


class EditionConceptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    edition_id: str
    chapter_id: str | None = None
    chunk_id: str | None = None
    concept_id: str
    canonical_name: str
    domain: str
    surface_form: str
    source_span: str
    extraction_method: str
    model_version: str
    confidence: float
    validation_status: str
    created_at: datetime


class EditionConceptReviewUpdate(BaseModel):
    validation_status: Literal["human_reviewed", "rejected", "ai_suggested"]


class NlpAnalyzeRequest(BaseModel):
    classifier_type: Literal["logistic_regression", "linear_svm"] = "logistic_regression"
    include_noun_phrases: bool = True


class EditionNlpAnalysisResponse(BaseModel):
    edition_id: str
    book_id: str
    categories: list[BookCategoryOut]
    concepts: list[EditionConceptOut]


class NlpEvaluationRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    task_type: str
    model_name: str
    model_version: str
    dataset_version: str
    split_strategy: str
    config: dict
    metrics: dict
    created_at: datetime


class NlpEvaluateRequest(BaseModel):
    seed: int = Field(default=42, ge=0, le=100000)
