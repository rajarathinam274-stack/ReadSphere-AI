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
  authors: Author[];
  editions: Edition[];
}

export interface BookListResponse {
  items: Book[];
  total: number;
  limit: number;
  offset: number;
}
