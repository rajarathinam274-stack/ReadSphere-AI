import type {
  Book,
  BookListResponse,
  Annotations,
  Bookmark,
  Chapter,
  ContentRights,
  Edition,
  EditionConcept,
  EditionFile,
  EditionNlpAnalysis,
  Highlight,
  InBookSearchResponse,
  IngestionJob,
  NlpEvaluationRun,
  OpenLibraryPage,
  ReaderPayload,
  ReadingNote,
  ReadingProgress,
  UploadIngestResponse,
  User
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

// Tokens last an hour. When one ends, the reader is asked to sign in again and the request that found out is sent
// again. Pages go on holding the token they started with, so nothing on screen is reloaded or lost.
const renewed = new Map<string, string>();
let askToSignIn: (() => Promise<string | null>) | null = null;
let asking: Promise<string | null> | null = null;

/** Say how to ask for a new token. Null means the reader declined. */
export function onSessionEnd(ask: () => Promise<string | null>) {
  askToSignIn = ask;
}

/** True when there is a working token to try again with. Requests that fail together ask once. */
async function renew(token: string, failed: string): Promise<boolean> {
  if ((renewed.get(token) ?? token) !== failed) return true; // another request has renewed it already
  asking ??= (askToSignIn?.() ?? Promise.resolve(null)).finally(() => {
    asking = null;
  });
  const fresh = await asking;
  if (fresh) renewed.set(token, fresh);
  return fresh !== null;
}

async function request<T>(path: string, options: RequestInit = {}, token?: string | null): Promise<T> {
  const headers = new Headers(options.headers);
  const isFormData = typeof FormData !== "undefined" && options.body instanceof FormData;
  if (!isFormData && !headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  const send = (bearer: string | null | undefined) => {
    if (bearer) headers.set("Authorization", `Bearer ${bearer}`);
    return fetch(`${API_BASE}${path}`, { ...options, headers });
  };
  const bearer = token && (renewed.get(token) ?? token);
  let res = await send(bearer);
  if (res.status === 401 && token && bearer && path !== "/auth/logout") {
    if (!(await renew(token, bearer))) throw new ApiError(401, "Your session has ended. Sign in and try again.");
    res = await send(renewed.get(token));
  }
  if (!res.ok) {
    let detail = res.status === 413 ? "That file is too large to upload." : `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") detail = data.detail;
    } catch {
      // keep fallback detail
    }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

/** Address of a cover, passed on by our own server. */
export const openLibraryCover = (coverId: number) => `${API_BASE}/open-library/covers/${coverId}`;

const MOST = 100; // books the server gives at once

/** The whole catalogue, for the rack and for librarians choosing a book. */
export async function listAllBooks(token: string, includeUnpublished = false): Promise<Book[]> {
  const items: Book[] = [];
  for (;;) {
    const page = await api.listBooks({ limit: MOST, offset: items.length, include_unpublished: includeUnpublished }, token);
    items.push(...page.items);
    if (page.items.length === 0 || items.length >= page.total) return items;
  }
}

export const api = {
  register: (payload: { email: string; display_name: string; password: string }) =>
    request<User>("/auth/register", { method: "POST", body: JSON.stringify(payload) }),

  login: (payload: { email: string; password: string }) =>
    request<{ access_token: string; token_type: string; expires_at: string }>("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload)
    }),

  logout: (token: string) => request<void>("/auth/logout", { method: "POST" }, token),

  getMe: (token: string) => request<User>("/users/me", {}, token),

  updateMe: (
    token: string,
    payload: { display_name?: string; preferred_language?: string; interested_subjects?: string[]; reading_goal?: string }
  ) => request<User>("/users/me", { method: "PATCH", body: JSON.stringify(payload) }, token),

  exportMe: (token: string) => request<Record<string, unknown>>("/users/me/export", {}, token),

  deleteMe: (token: string) => request<void>("/users/me", { method: "DELETE" }, token),

  listBooks: (
    params: { q?: string; language?: string; include_unpublished?: boolean; limit?: number; offset?: number },
    token?: string | null
  ) => {
    const query = new URLSearchParams();
    if (params.q) query.set("q", params.q);
    if (params.language) query.set("language", params.language);
    if (params.include_unpublished) query.set("include_unpublished", "true");
    if (params.limit) query.set("limit", String(params.limit));
    if (params.offset) query.set("offset", String(params.offset));
    const suffix = query.toString() ? `?${query.toString()}` : "";
    return request<BookListResponse>(`/books${suffix}`, {}, token);
  },

  getBook: (bookId: string, token?: string | null) => request<Book>(`/books/${encodeURIComponent(bookId)}`, {}, token),

  createBook: (
    token: string,
    payload: {
      title: string;
      subtitle?: string;
      description?: string;
      language: string;
      subjects: string[];
      publication_status: "draft" | "published" | "restricted" | "unpublished";
      authors: { name: string }[];
    }
  ) => request<Book>("/books", { method: "POST", body: JSON.stringify(payload) }, token),

  searchOpenLibrary: (token: string, words: string, page: number) =>
    request<OpenLibraryPage>(`/open-library/search?${new URLSearchParams({ q: words, page: String(page) })}`, {}, token),

  addFromOpenLibrary: (token: string, id: string) =>
    request<Book>("/open-library/books", { method: "POST", body: JSON.stringify({ id }) }, token),

  listContentRights: (token: string) => request<ContentRights[]>("/content-rights", {}, token),

  createContentRights: (
    token: string,
    payload: {
      source_name: string;
      licence_name: string;
      jurisdiction: string;
      allow_metadata: boolean;
      allow_storage: boolean;
      allow_local_processing: boolean;
      allow_display: boolean;
      attribution_text?: string;
      evidence_notes?: string;
      source_url?: string;
    }
  ) => request<ContentRights>("/content-rights", { method: "POST", body: JSON.stringify(payload) }, token),

  verifyContentRights: (token: string, rightsId: string, evidenceNotes?: string) =>
    request<ContentRights>(
      `/content-rights/${rightsId}`,
      {
        method: "PATCH",
        body: JSON.stringify({
          verification_status: "verified",
          ...(evidenceNotes ? { evidence_notes: evidenceNotes } : {})
        })
      },
      token
    ),

  createEdition: (
    token: string,
    bookId: string,
    payload: {
      rights_id?: string;
      edition_label?: string;
      format_type: "digital" | "pdf" | "epub" | "print";
    }
  ) => request<Edition>(`/books/${bookId}/editions`, { method: "POST", body: JSON.stringify(payload) }, token),

  importEpub: (token: string, editionId: string, file: File) =>
    request<{ edition_id: string; chapter_count: number }>(`/editions/${editionId}/epub`,
      { method: "POST", headers: { "Content-Type": "application/epub+zip" }, body: file }, token),

  addChapter: (
    token: string,
    editionId: string,
    payload: { chapter_number: number; title: string; content_text: string }
  ) => request<Chapter>(`/editions/${editionId}/chapters`, { method: "POST", body: JSON.stringify(payload) }, token),

  openReader: (token: string, editionId: string) =>
    request<ReaderPayload>(`/editions/${editionId}/reader`, {}, token),

  searchInEdition: (token: string, editionId: string, query: string) =>
    request<InBookSearchResponse>(
      `/editions/${editionId}/search?q=${encodeURIComponent(query)}`,
      {},
      token
    ),

  listReadingProgress: (token: string) => request<ReadingProgress[]>("/reading-progress", {}, token),

  saveReadingProgress: (
    token: string,
    editionId: string,
    payload: { location: string; progress: number }
  ) =>
    request<ReadingProgress>(
      `/reading-progress/${editionId}`,
      { method: "PUT", body: JSON.stringify(payload) },
      token
    ),

  listAnnotations: (token: string) => request<Annotations>("/annotations", {}, token),

  createBookmark: (
    token: string,
    payload: { edition_id: string; location: string; label?: string }
  ) => request<Bookmark>("/bookmarks", { method: "POST", body: JSON.stringify(payload) }, token),

  deleteBookmark: (token: string, bookmarkId: string) =>
    request<void>(`/bookmarks/${bookmarkId}`, { method: "DELETE" }, token),

  createHighlight: (
    token: string,
    payload: {
      edition_id: string;
      location: string;
      selected_text: string;
      color: "amber" | "emerald" | "sky" | "rose";
    }
  ) => request<Highlight>("/highlights", { method: "POST", body: JSON.stringify(payload) }, token),

  deleteHighlight: (token: string, highlightId: string) =>
    request<void>(`/highlights/${highlightId}`, { method: "DELETE" }, token),

  createNote: (
    token: string,
    payload: { edition_id: string; location: string; content: string }
  ) => request<ReadingNote>("/notes", { method: "POST", body: JSON.stringify(payload) }, token),

  updateNote: (token: string, noteId: string, payload: { content: string }) =>
    request<ReadingNote>(`/notes/${noteId}`, { method: "PATCH", body: JSON.stringify(payload) }, token),

  deleteNote: (token: string, noteId: string) =>
    request<void>(`/notes/${noteId}`, { method: "DELETE" }, token),

  uploadEditionFile: (token: string, editionId: string, file: File, processImmediately = true) => {
    const form = new FormData();
    form.append("file", file);
    form.append("process_immediately", String(processImmediately));
    return request<UploadIngestResponse>(
      `/editions/${editionId}/upload`,
      { method: "POST", body: form },
      token
    );
  },

  listEditionFiles: (token: string, editionId: string) =>
    request<EditionFile[]>(`/editions/${editionId}/files`, {}, token),

  updateFileApproval: (
    token: string,
    fileId: string,
    approvalStatus: "approved" | "pending_review" | "restricted"
  ) =>
    request<EditionFile>(
      `/files/${fileId}/approval`,
      { method: "PATCH", body: JSON.stringify({ approval_status: approvalStatus }) },
      token
    ),

  deleteEditionFile: (token: string, fileId: string) =>
    request<void>(`/files/${fileId}`, { method: "DELETE" }, token),

  listIngestionJobs: (token: string, editionId: string) =>
    request<IngestionJob[]>(`/editions/${editionId}/ingestion-jobs`, {}, token),

  retryIngestionJob: (token: string, jobId: string) =>
    request<IngestionJob>(`/ingestion-jobs/${jobId}/retry`, { method: "POST" }, token),

  analyzeEditionNlp: (
    token: string,
    editionId: string,
    classifierType: "logistic_regression" | "linear_svm" = "logistic_regression"
  ) =>
    request<EditionNlpAnalysis>(
      `/editions/${editionId}/analyze`,
      {
        method: "POST",
        body: JSON.stringify({ classifier_type: classifierType, include_noun_phrases: true })
      },
      token
    ),

  getEditionNlpAnalysis: (token: string, editionId: string) =>
    request<EditionNlpAnalysis>(`/editions/${editionId}/analysis`, {}, token),

  reviewEditionConcept: (
    token: string,
    linkId: string,
    validationStatus: "human_reviewed" | "rejected" | "ai_suggested"
  ) =>
    request<EditionConcept>(
      `/edition-concepts/${linkId}`,
      { method: "PATCH", body: JSON.stringify({ validation_status: validationStatus }) },
      token
    ),

  runNlpEvaluations: (token: string, seed = 42) =>
    request<NlpEvaluationRun[]>(
      "/nlp/evaluate",
      { method: "POST", body: JSON.stringify({ seed }) },
      token
    ),

  listNlpEvaluations: (token: string) => request<NlpEvaluationRun[]>("/nlp/evaluations", {}, token)
};
