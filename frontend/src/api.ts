import type {
  Book,
  BookListResponse,
  Bookmark,
  Chapter,
  ContentRights,
  Edition,
  Highlight,
  InBookSearchResponse,
  ReaderPayload,
  ReadingNote,
  ReadingProgress,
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

async function request<T>(path: string, options: RequestInit = {}, token?: string | null): Promise<T> {
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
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

  listBooks: (params: { q?: string; language?: string; include_unpublished?: boolean }, token?: string | null) => {
    const query = new URLSearchParams();
    if (params.q) query.set("q", params.q);
    if (params.language) query.set("language", params.language);
    if (params.include_unpublished) query.set("include_unpublished", "true");
    const suffix = query.toString() ? `?${query.toString()}` : "";
    return request<BookListResponse>(`/books${suffix}`, {}, token);
  },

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

  verifyContentRights: (token: string, rightsId: string) =>
    request<ContentRights>(
      `/content-rights/${rightsId}`,
      { method: "PATCH", body: JSON.stringify({ verification_status: "verified" }) },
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
    request<void>(`/notes/${noteId}`, { method: "DELETE" }, token)
};
