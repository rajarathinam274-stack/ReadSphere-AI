import { FormEvent, useCallback, useEffect, useState } from "react";
import { api, ApiError } from "./api";
import { ReaderView } from "./ReaderView";
import type { Book, ReadingProgress, User } from "./types";

type ViewTab = "discover" | "library" | "reader" | "librarian" | "profile" | "auth";

export function App() {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem("readsphere_token"));
  const [user, setUser] = useState<User | null>(null);
  const [tab, setTab] = useState<ViewTab>("discover");
  const [activeEditionId, setActiveEditionId] = useState<string | null>(null);

  const [books, setBooks] = useState<Book[]>([]);
  const [booksLoading, setBooksLoading] = useState(false);
  const [booksError, setBooksError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedBook, setSelectedBook] = useState<Book | null>(null);
  const [progressList, setProgressList] = useState<ReadingProgress[]>([]);

  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [newTitle, setNewTitle] = useState("");
  const [newAuthor, setNewAuthor] = useState("");
  const [newSubjects, setNewSubjects] = useState("");
  const [newDescription, setNewDescription] = useState("");
  const [newStatus, setNewStatus] = useState<"draft" | "published">("published");
  const [newChapterTitle, setNewChapterTitle] = useState("");
  const [newChapterText, setNewChapterText] = useState("");

  const loadUser = useCallback(async (activeToken: string | null) => {
    if (!activeToken) {
      setUser(null);
      setProgressList([]);
      return;
    }
    try {
      const [profile, progress] = await Promise.all([
        api.getMe(activeToken),
        api.listReadingProgress(activeToken)
      ]);
      setUser(profile);
      setProgressList(progress);
    } catch {
      localStorage.removeItem("readsphere_token");
      setToken(null);
      setUser(null);
      setProgressList([]);
    }
  }, []);

  const loadBooks = useCallback(async () => {
    setBooksLoading(true);
    setBooksError(null);
    try {
      const includeUnpublished = user?.role === "librarian" || user?.role === "admin";
      const data = await api.listBooks({ q: searchQuery, include_unpublished: includeUnpublished }, token);
      setBooks(data.items);
    } catch (err) {
      setBooksError(err instanceof ApiError ? err.message : "Could not load catalogue.");
    } finally {
      setBooksLoading(false);
    }
  }, [searchQuery, token, user?.role]);

  useEffect(() => {
    void loadUser(token);
  }, [token, loadUser]);

  useEffect(() => {
    void loadBooks();
  }, [loadBooks]);

  async function handleAuthSubmit(e: FormEvent) {
    e.preventDefault();
    setErrorMessage(null);
    setStatusMessage(null);
    try {
      if (authMode === "register") {
        await api.register({ email, display_name: displayName, password });
        setStatusMessage("Account created. Signing you in...");
      }
      const res = await api.login({ email, password });
      localStorage.setItem("readsphere_token", res.access_token);
      setToken(res.access_token);
      setTab("discover");
      setPassword("");
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.message : "Authentication failed.");
    }
  }

  async function handleLogout() {
    if (token) {
      try {
        await api.logout(token);
      } catch {
        // Clear local session regardless
      }
    }
    localStorage.removeItem("readsphere_token");
    setToken(null);
    setUser(null);
    setTab("discover");
  }

  async function handleCreateBookWithSampleEdition(e: FormEvent) {
    e.preventDefault();
    if (!token) return;
    setErrorMessage(null);
    setStatusMessage(null);
    try {
      const book = await api.createBook(token, {
        title: newTitle,
        description: newDescription || undefined,
        language: "en",
        subjects: newSubjects
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        publication_status: newStatus,
        authors: newAuthor.trim() ? [{ name: newAuthor.trim() }] : []
      });

      if (newChapterTitle.trim() && newChapterText.trim()) {
        const rights = await api.createContentRights(token, {
          source_name: "Librarian Direct Upload",
          licence_name: "CC BY",
          jurisdiction: "GLOBAL-CC",
          allow_metadata: true,
          allow_storage: true,
          allow_local_processing: true,
          allow_display: true,
          attribution_text: "Verified by Librarian for ReadSphere AI Reader"
        });
        await api.verifyContentRights(token, rights.id);
        const edition = await api.createEdition(token, book.id, {
          rights_id: rights.id,
          edition_label: "Digital Edition",
          format_type: "epub"
        });
        await api.addChapter(token, edition.id, {
          chapter_number: 1,
          title: newChapterTitle.trim(),
          content_text: newChapterText.trim()
        });
      }

      setNewTitle("");
      setNewAuthor("");
      setNewSubjects("");
      setNewDescription("");
      setNewChapterTitle("");
      setNewChapterText("");
      setStatusMessage("Book created in catalogue.");
      await loadBooks();
      setTab("discover");
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.message : "Failed to create book.");
    }
  }

  async function handleExportProfile() {
    if (!token) return;
    const exported = await api.exportMe(token);
    const blob = new Blob([JSON.stringify(exported, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "readsphere-personal-data.json";
    link.click();
    URL.revokeObjectURL(url);
  }

  function openEditionInReader(editionId: string) {
    if (!token) {
      setTab("auth");
      setErrorMessage("Please sign in to open books in the Reader.");
      return;
    }
    setActiveEditionId(editionId);
    setTab("reader");
  }

  const isLibrarianOrAdmin = user?.role === "librarian" || user?.role === "admin";

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4">
          <div>
            <span className="text-lg font-semibold tracking-tight text-indigo-400">ReadSphere AI</span>
            <span className="ml-2 rounded bg-slate-800 px-2 py-0.5 text-xs text-slate-300">
              Digital Library v1
            </span>
          </div>
          <nav aria-label="Primary" className="flex flex-wrap items-center gap-2 text-sm">
            <button
              type="button"
              onClick={() => setTab("discover")}
              className={`rounded px-3 py-1.5 ${tab === "discover" ? "bg-indigo-600 text-white" : "text-slate-300 hover:bg-slate-800"}`}
            >
              Discover
            </button>
            {user && (
              <button
                type="button"
                onClick={() => {
                  void loadUser(token);
                  setTab("library");
                }}
                className={`rounded px-3 py-1.5 ${tab === "library" ? "bg-indigo-600 text-white" : "text-slate-300 hover:bg-slate-800"}`}
              >
                My Library
              </button>
            )}
            {isLibrarianOrAdmin && (
              <button
                type="button"
                onClick={() => setTab("librarian")}
                className={`rounded px-3 py-1.5 ${tab === "librarian" ? "bg-indigo-600 text-white" : "text-slate-300 hover:bg-slate-800"}`}
              >
                Librarian
              </button>
            )}
            {user ? (
              <>
                <button
                  type="button"
                  onClick={() => setTab("profile")}
                  className={`rounded px-3 py-1.5 ${tab === "profile" ? "bg-indigo-600 text-white" : "text-slate-300 hover:bg-slate-800"}`}
                >
                  {user.display_name} ({user.role})
                </button>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="rounded border border-slate-700 px-3 py-1.5 text-slate-300 hover:bg-slate-800"
                >
                  Sign out
                </button>
              </>
            ) : (
              <button
                type="button"
                onClick={() => setTab("auth")}
                className="rounded bg-indigo-600 px-3 py-1.5 text-white hover:bg-indigo-500"
              >
                Sign in
              </button>
            )}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-8">
        {statusMessage && (
          <div className="mb-4 rounded border border-emerald-700 bg-emerald-950/60 px-4 py-2 text-sm text-emerald-200">
            {statusMessage}
          </div>
        )}
        {errorMessage && (
          <div className="mb-4 rounded border border-rose-700 bg-rose-950/60 px-4 py-2 text-sm text-rose-200">
            {errorMessage}
          </div>
        )}

        {tab === "discover" && (
          <section aria-labelledby="catalogue-heading">
            <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h1 id="catalogue-heading" className="text-2xl font-bold">
                  Rights-Aware Book Catalogue
                </h1>
                <p className="text-sm text-slate-400">
                  Discover books and open rights-verified editions in the interactive Web Reader.
                </p>
              </div>
              <div className="flex gap-2">
                <input
                  type="search"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search title or description..."
                  aria-label="Search catalogue"
                  className="rounded border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 placeholder-slate-500"
                />
                <button
                  type="button"
                  onClick={() => void loadBooks()}
                  className="rounded bg-slate-800 px-3 py-2 text-sm hover:bg-slate-700"
                >
                  Refresh
                </button>
              </div>
            </div>

            {booksLoading && <p className="text-sm text-slate-400">Loading catalogue...</p>}
            {booksError && (
              <div className="rounded border border-rose-800 bg-rose-950/50 p-4 text-sm text-rose-200">
                <p>{booksError}</p>
                <button
                  type="button"
                  onClick={() => void loadBooks()}
                  className="mt-2 rounded bg-rose-800 px-3 py-1 text-xs text-white"
                >
                  Retry
                </button>
              </div>
            )}
            {!booksLoading && !booksError && books.length === 0 && (
              <div className="rounded border border-slate-800 bg-slate-900/60 p-8 text-center text-sm text-slate-400">
                No books match your query yet. Sign in as a librarian to add authorized catalogue records.
              </div>
            )}

            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {books.map((book) => (
                <article
                  key={book.id}
                  className="flex flex-col justify-between rounded-lg border border-slate-800 bg-slate-900/70 p-4"
                >
                  <div>
                    <div className="mb-2 flex items-center justify-between text-xs text-slate-400">
                      <span className="uppercase">{book.language}</span>
                      <span className="rounded bg-slate-800 px-2 py-0.5">{book.publication_status}</span>
                    </div>
                    <h2 className="text-lg font-semibold text-slate-100">{book.title}</h2>
                    {book.authors.length > 0 && (
                      <p className="mt-1 text-xs text-indigo-300">
                        {book.authors.map((a) => a.name).join(", ")}
                      </p>
                    )}
                    {book.description && (
                      <p className="mt-2 line-clamp-3 text-sm text-slate-400">{book.description}</p>
                    )}
                  </div>
                  <div className="mt-4 flex items-center justify-between border-t border-slate-800 pt-3 text-xs">
                    <span className="text-slate-400">{book.editions.length} edition(s)</span>
                    <div className="flex gap-3">
                      {book.editions[0] && (
                        <button
                          type="button"
                          onClick={() => openEditionInReader(book.editions[0].id)}
                          className="font-medium text-emerald-400 hover:underline"
                        >
                          Read
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => setSelectedBook(book)}
                        className="text-indigo-400 hover:underline"
                      >
                        Details & rights
                      </button>
                    </div>
                  </div>
                </article>
              ))}
            </div>

            {selectedBook && (
              <div className="mt-6 rounded-lg border border-indigo-800 bg-slate-900 p-5">
                <div className="flex items-start justify-between">
                  <div>
                    <h3 className="text-xl font-bold">{selectedBook.title}</h3>
                    <p className="text-sm text-slate-400">
                      Subjects: {selectedBook.subjects.length ? selectedBook.subjects.join(", ") : "None recorded"}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setSelectedBook(null)}
                    className="rounded bg-slate-800 px-2 py-1 text-xs"
                  >
                    Close
                  </button>
                </div>
                <div className="mt-4 space-y-2 text-sm">
                  <h4 className="font-semibold text-slate-200">Editions & Rights Status</h4>
                  {selectedBook.editions.length === 0 ? (
                    <p className="text-slate-400">No editions attached yet (metadata-only record).</p>
                  ) : (
                    selectedBook.editions.map((ed) => (
                      <div
                        key={ed.id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-800 bg-slate-950 p-3"
                      >
                        <div>
                          <div className="font-medium">
                            {ed.edition_label ?? "Standard Edition"} ({ed.format_type})
                          </div>
                          <div className="text-xs text-slate-400">
                            Rights:{" "}
                            {ed.rights
                              ? `${ed.rights.licence_name} (${ed.rights.jurisdiction}) — status: ${ed.rights.verification_status}`
                              : "No rights record attached"}
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={() => openEditionInReader(ed.id)}
                          className="rounded bg-indigo-600 px-3 py-1.5 text-xs text-white hover:bg-indigo-500"
                        >
                          Open in Reader
                        </button>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}
          </section>
        )}

        {tab === "library" && user && (
          <section className="space-y-4">
            <h1 className="text-2xl font-bold">My Library & Reading Progress</h1>
            <p className="text-sm text-slate-400">
              Your reading history and annotations are private by default.
            </p>
            {progressList.length === 0 ? (
              <div className="rounded border border-slate-800 bg-slate-900 p-6 text-sm text-slate-400">
                You have not started reading any editions yet. Open a book from Discover to begin.
              </div>
            ) : (
              <div className="grid gap-3 md:grid-cols-2">
                {progressList.map((item) => (
                  <div
                    key={item.edition_id}
                    className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-900 p-4"
                  >
                    <div>
                      <div className="text-sm font-semibold">Edition {item.edition_id.slice(0, 8)}...</div>
                      <div className="text-xs text-slate-400">
                        Location: {item.location} • {item.progress}% complete
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => openEditionInReader(item.edition_id)}
                      className="rounded bg-indigo-600 px-3 py-1.5 text-xs text-white"
                    >
                      Resume
                    </button>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

        {tab === "reader" && token && activeEditionId && (
          <ReaderView
            token={token}
            editionId={activeEditionId}
            onBack={() => {
              void loadUser(token);
              setTab("discover");
            }}
          />
        )}

        {tab === "auth" && (
          <section className="mx-auto max-w-md rounded-lg border border-slate-800 bg-slate-900 p-6">
            <h1 className="text-xl font-bold">{authMode === "login" ? "Sign in to ReadSphere AI" : "Create Reader Account"}</h1>
            <form onSubmit={handleAuthSubmit} className="mt-4 space-y-4">
              {authMode === "register" && (
                <div>
                  <label className="block text-sm text-slate-300">Display Name</label>
                  <input
                    required
                    minLength={2}
                    value={displayName}
                    onChange={(e) => setDisplayName(e.target.value)}
                    className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
              )}
              <div>
                <label className="block text-sm text-slate-300">Email</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm text-slate-300">Password</label>
                <input
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                />
              </div>
              <button type="submit" className="w-full rounded bg-indigo-600 py-2 text-sm font-medium text-white hover:bg-indigo-500">
                {authMode === "login" ? "Sign in" : "Register"}
              </button>
            </form>
            <button
              type="button"
              onClick={() => setAuthMode(authMode === "login" ? "register" : "login")}
              className="mt-4 text-xs text-indigo-400 hover:underline"
            >
              {authMode === "login" ? "Need an account? Register as Reader" : "Already have an account? Sign in"}
            </button>
          </section>
        )}

        {tab === "librarian" && isLibrarianOrAdmin && (
          <section className="mx-auto max-w-xl rounded-lg border border-slate-800 bg-slate-900 p-6">
            <h1 className="text-xl font-bold">Add Book & Optional Authorized Chapter</h1>
            <form onSubmit={handleCreateBookWithSampleEdition} className="mt-4 space-y-4">
              <div>
                <label className="block text-sm text-slate-300">Title</label>
                <input
                  required
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm text-slate-300">Primary Author</label>
                <input
                  value={newAuthor}
                  onChange={(e) => setNewAuthor(e.target.value)}
                  className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm text-slate-300">Subjects (comma-separated)</label>
                <input
                  value={newSubjects}
                  onChange={(e) => setNewSubjects(e.target.value)}
                  className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm text-slate-300">Description</label>
                <textarea
                  rows={2}
                  value={newDescription}
                  onChange={(e) => setNewDescription(e.target.value)}
                  className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm text-slate-300">Publication Status</label>
                <select
                  value={newStatus}
                  onChange={(e) => setNewStatus(e.target.value as "draft" | "published")}
                  className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                >
                  <option value="published">Published</option>
                  <option value="draft">Draft</option>
                </select>
              </div>
              <div className="border-t border-slate-800 pt-3">
                <p className="mb-2 text-xs text-slate-400">
                  Optional: attach a CC-BY verified Edition & Chapter 1 for immediate reading
                </p>
                <input
                  value={newChapterTitle}
                  onChange={(e) => setNewChapterTitle(e.target.value)}
                  placeholder="Chapter 1 Title (optional)"
                  className="mb-2 w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                />
                <textarea
                  rows={3}
                  value={newChapterText}
                  onChange={(e) => setNewChapterText(e.target.value)}
                  placeholder="Chapter 1 Content (optional)"
                  className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                />
              </div>
              <button type="submit" className="rounded bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500">
                Save Book
              </button>
            </form>
          </section>
        )}

        {tab === "profile" && user && (
          <section className="mx-auto max-w-xl rounded-lg border border-slate-800 bg-slate-900 p-6">
            <h1 className="text-xl font-bold">Profile & Personal Data Control</h1>
            <dl className="mt-4 space-y-2 text-sm">
              <div>
                <dt className="text-slate-400">Display Name</dt>
                <dd>{user.display_name}</dd>
              </div>
              <div>
                <dt className="text-slate-400">Email</dt>
                <dd>{user.email}</dd>
              </div>
              <div>
                <dt className="text-slate-400">Role</dt>
                <dd className="uppercase">{user.role}</dd>
              </div>
            </dl>
            <div className="mt-6 flex gap-3">
              <button
                type="button"
                onClick={() => void handleExportProfile()}
                className="rounded bg-slate-800 px-4 py-2 text-sm hover:bg-slate-700"
              >
                Export My Data (JSON)
              </button>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
export default App;
