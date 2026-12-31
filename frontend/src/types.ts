export type UserRole = "reader" | "researcher" | "librarian" | "admin";

export interface UserPreferences {
  preferred_language: string;
  interested_subjects: string[];
  reading_goal: string | null;
}

export interface User {
  id: string;
  email: string;
  display_name: string;
  role: UserRole;
  status: string;
  created_at: string;
  preferences: UserPreferences | null;
}

export interface Author {
  id: string;
  name: string;
  biography: string | null;
  external_id: string | null;
}

export interface ContentRights {
  id: string;
  source_name: string;
  source_url: string | null;
  copyright_owner: string | null;
  licence_name: string;
  licence_version: string | null;
  jurisdiction: string;
  allow_metadata: boolean;
  allow_storage: boolean;
  allow_local_processing: boolean;
  allow_external_llm: boolean;
  allow_derivatives: boolean;
  allow_display: boolean;
  allow_redistribution: boolean;
  allow_model_training: boolean;
  verification_status: string;
}

export interface ContentRightsSummary {
  licence_name: string;
  licence_version: string | null;
  jurisdiction: string;
  attribution_text: string | null;
  verification_status: string;
}

export interface Edition {
  id: string;
  book_id: string;
  rights_id: string | null;
  isbn_10: string | null;
  isbn_13: string | null;
  publisher: string | null;
  publication_date: string | null;
  edition_label: string | null;
  format_type: string;
  access_expires_at: string | null;
  rights: ContentRightsSummary | null;
}

export interface Chapter {
  id: string;
  edition_id: string;
  chapter_number: number;
  title: string;
  location_metadata: Record<string, unknown>;
  content_text: string;
  checksum: string;
  created_at: string;
}

export interface ReadingProgress {
  user_id: string;
  edition_id: string;
  location: string;
  progress: number;
  updated_at: string;
}

export interface Bookmark {
  id: string;
  user_id: string;
  edition_id: string;
  location: string;
  label: string | null;
  created_at: string;
}

export interface Highlight {
  id: string;
  user_id: string;
  edition_id: string;
  location: string;
  selected_text: string;
  color: "amber" | "emerald" | "sky" | "rose";
  created_at: string;
}

export interface ReadingNote {
  id: string;
  user_id: string;
  edition_id: string;
  location: string;
  content: string;
  visibility: string;
  created_at: string;
  updated_at: string;
}

export interface AnnotatedBook {
  edition_id: string;
  book_id: string;
  title: string;
  authors: string[];
  edition_label: string | null;
  /** Why the book cannot be opened now, when it cannot. */
  unavailable_reason: string | null;
}

export interface Annotations {
  books: AnnotatedBook[];
  bookmarks: Bookmark[];
  highlights: Highlight[];
  notes: ReadingNote[];
}

export interface ReaderPayload {
  book_id: string;
  book_title: string;
  edition_id: string;
  edition_label: string | null;
  format_type: string;
  attribution_text: string | null;
  chapters: Chapter[];
  reading_progress: ReadingProgress | null;
  bookmarks: Bookmark[];
  highlights: Highlight[];
  notes: ReadingNote[];
}

export interface InBookSearchHit {
  chapter_id: string;
  chapter_number: number;
  chapter_title: string;
  location: string;
  snippet: string;
}

export interface InBookSearchResponse {
  edition_id: string;
  query: string;
  total_hits: number;
  hits: InBookSearchHit[];
}

export interface Book {
  id: string;
  title: string;
  subtitle: string | null;
  description: string | null;
  language: string;
  subjects: string[];
  publication_status: string;
  created_at: string;
  updated_at: string;
  open_library_id: string | null;
  open_library_cover: number | null;
  authors: Author[];
  editions: Edition[];
}

/** A book Open Library knows of. */
export interface OpenLibraryBook {
  id: string;
  title: string;
  subtitle: string | null;
  authors: string[];
  first_published: number | null;
  cover: number | null;
  access: "free" | "borrow" | "none";
  /** This catalogue's own record of it. */
  book_id: string | null;
}

export interface OpenLibraryPage {
  items: OpenLibraryBook[];
  total: number;
  page: number;
  has_more: boolean;
}

export interface BookListResponse {
  items: Book[];
  total: number;
  limit: number;
  offset: number;
}

export interface EditionFile {
  id: string;
  edition_id: string;
  original_filename: string;
  file_format: string;
  mime_type: string;
  byte_size: number;
  sha256_checksum: string;
  validation_status: string;
  approval_status: "approved" | "pending_review" | "restricted";
  needs_ocr: boolean;
  created_at: string;
}

export interface IngestionJob {
  id: string;
  edition_id: string;
  edition_file_id: string | null;
  idempotency_key: string;
  status: string;
  stage: string;
  attempts: number;
  error_message: string | null;
  stats: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}

export interface UploadIngestResponse {
  file: EditionFile;
  job: IngestionJob;
  deduplicated: boolean;
}

export interface BookCategory {
  id: string;
  book_id: string;
  category_id: string;
  category_slug: string;
  category_name: string;
  source: string;
  confidence: number;
  validation_status: string;
  model_version: string;
}

export interface EditionConcept {
  id: string;
  edition_id: string;
  chapter_id: string | null;
  chunk_id: string | null;
  concept_id: string;
  canonical_name: string;
  domain: string;
  surface_form: string;
  source_span: string;
  extraction_method: string;
  model_version: string;
  confidence: number;
  validation_status: string;
  created_at: string;
}

export interface EditionNlpAnalysis {
  edition_id: string;
  book_id: string;
  categories: BookCategory[];
  concepts: EditionConcept[];
}

export interface NlpEvaluationRun {
  id: string;
  task_type: string;
  model_name: string;
  model_version: string;
  dataset_version: string;
  split_strategy: string;
  config: Record<string, unknown>;
  metrics: Record<string, unknown>;
  created_at: string;
}
