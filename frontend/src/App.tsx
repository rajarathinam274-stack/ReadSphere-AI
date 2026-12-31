import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, setUnauthorizedHandler } from "./api";
import { LibrarianIngestionPanel } from "./LibrarianIngestionPanel";
import { MyLibrary } from "./library/MyLibrary";
import { NlpInsightsPanel } from "./NlpInsightsPanel";
import { ReaderView } from "./ReaderView";
import type { Book, ReadingProgress, User } from "./types";

type ViewTab = "discover" | "library" | "reader" | "librarian" | "profile" | "auth";

/** The catalogue API defaults to 20 per page; Discover asks for a page at a time instead of stopping there. */
const PAGE_SIZE = 20;

export function App() {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem("readsphere_token"));
  const [user, setUser] = useState<User | null>(null);
  const [tab, setTab] = useState<ViewTab>("discover");
  const [menuOpen, setMenuOpen] = useState(false);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const [activeEditionId, setActiveEditionId] = useState<string | null>(null);
  const [startChapter, setStartChapter] = useState<number | undefined>();
  const [readerCameFrom, setReaderCameFrom] = useState<"discover" | "library">("discover");

  const [books, setBooks] = useState<Book[]>([]);
  const [booksTotal, setBooksTotal] = useState(0);
  const [booksLoading, setBooksLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [booksError, setBooksError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedBook, setSelectedBook] = useState<Book | null>(null);
  const [progressList, setProgressList] = useState<ReadingProgress[]>([]);

  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [deleteConfirm, setDeleteConfirm] = useState("");
  const [deletingAccount, setDeletingAccount] = useState(false);
  const [email, setEmail] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [epubBookId, setEpubBookId] = useState("");
  const [epubFile, setEpubFile] = useState<File | null>(null);
  const [source, setSource] = useState("");
  const [licence, setLicence] = useState("");
  const [jurisdiction, setJurisdiction] = useState("");
  const [evidence, setEvidence] = useState("");
  const [attribution, setAttribution] = useState("");
  const [importing, setImporting] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newAuthor, setNewAuthor] = useState("");
  const [newSubjects, setNewSubjects] = useState("");
  const [newDescription, setNewDescription] = useState("");
  const [newStatus, setNewStatus] = useState<"draft" | "published">("published");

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

  // One place ends the session, so an expired token surfaces as "sign in again" instead of a failed save.
  useEffect(() => {
    setUnauthorizedHandler(() => {
      localStorage.removeItem("readsphere_token");
      setToken(null);
      setUser(null);
      setProgressList([]);
      setActiveEditionId(null);
      setDeleteConfirm("");
      setBooks([]);
      setBooksTotal(0);
      setTab("auth");
      setErrorMessage(
        "Your session expired. Sign in again to keep reading — nothing you had already saved is lost."
      );
    });
    return () => setUnauthorizedHandler(null);
  }, []);

  const loadBooks = useCallback(async () => {
    setBooksLoading(true);
    setBooksError(null);
    try {
      const includeUnpublished = user?.role === "librarian" || user?.role === "admin";
      const data = await api.listBooks(
        { q: searchQuery, include_unpublished: includeUnpublished, limit: PAGE_SIZE, offset: 0 },
        token
      );
      setBooks(data.items);
      setBooksTotal(data.total);
    } catch (err) {
      setBooksError(err instanceof ApiError ? err.message : "Could not load catalogue.");
    } finally {
      setBooksLoading(false);
    }
  }, [searchQuery, token, user?.role]);

  // The server counts the whole catalogue; without this, a library of 300 titles looked like one of 20.
  const loadMoreBooks = useCallback(async () => {
    if (loadingMore || books.length >= booksTotal) return;
    setLoadingMore(true);
    setBooksError(null);
    try {
      const includeUnpublished = user?.role === "librarian" || user?.role === "admin";
      const data = await api.listBooks(
        {
          q: searchQuery,
          include_unpublished: includeUnpublished,
          limit: PAGE_SIZE,
          offset: books.length
        },
        token
      );
      setBooks((loaded) => [...loaded, ...data.items]);
      setBooksTotal(data.total);
    } catch (err) {
      setBooksError(err instanceof ApiError ? err.message : "Could not load more books.");
    } finally {
      setLoadingMore(false);
    }
  }, [books.length, booksTotal, loadingMore, searchQuery, token, user?.role]);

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

  async function handleCreateBook(e: FormEvent) {
    e.preventDefault();
    if (!token) return;
    setErrorMessage(null);
    setStatusMessage(null);
    try {
      await api.createBook(token, {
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

      setNewTitle("");
      setNewAuthor("");
      setNewSubjects("");
      setNewDescription("");
      setStatusMessage(
        "Book created in catalogue. Full-text chapters can be attached only after a content " +
          "rights record with documented evidence is verified — auto-attaching rights is not allowed."
      );
      await loadBooks();
      setTab("discover");
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.message : "Failed to create book.");
    }
  }

  async function handleEpubImport(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!token || !epubFile || !epubBookId || importing) return;
    setErrorMessage(null);
    setStatusMessage(null);
    setImporting(true);
    let editionId: string | undefined;
    try {
      const rights = await api.createContentRights(token, {
        source_name: source, licence_name: licence, jurisdiction,
        evidence_notes: evidence, attribution_text: attribution || undefined,
        allow_metadata: true, allow_storage: true, allow_local_processing: true, allow_display: true
      });
      await api.verifyContentRights(token, rights.id);
      const edition = await api.createEdition(token, epubBookId, {
        rights_id: rights.id, edition_label: "EPUB", format_type: "epub"
      });
      editionId = edition.id;
      const result = await api.importEpub(token, edition.id, epubFile);
      setStatusMessage(`Imported ${result.chapter_count} chapters. Open the book from Discover.`);
      setEpubFile(null);
      await loadBooks();
    } catch (err) {
      const detail = err instanceof ApiError ? err.message : "Import failed.";
      setErrorMessage(`${detail}${editionId ? ` An empty edition was created (${editionId}); contact an administrator before retrying.` : ""}`);
    } finally {
      setImporting(false);
    }
  }

  async function handleDeleteAccount() {
    if (!token || deleteConfirm !== "DELETE" || deletingAccount) return;
    setErrorMessage(null);
    setStatusMessage(null);
    setDeletingAccount(true);
    try {
      await api.deleteMe(token);
      localStorage.removeItem("readsphere_token");
      setToken(null);
      setUser(null);
      setProgressList([]);
      setSelectedBook(null);
      setDeleteConfirm("");
      setTab("discover");
      setStatusMessage("Your account and personal data have been deleted.");
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.message : "Could not delete the account.");
    } finally {
      setDeletingAccount(false);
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

  function openEditionInReader(editionId: string, chapter?: number) {
    if (!token) {
      setTab("auth");
      setErrorMessage("Please sign in to open books in the Reader.");
      return;
    }
    setActiveEditionId(editionId);
    setStartChapter(chapter);
    setReaderCameFrom(tab === "library" ? "library" : "discover");
    setTab("reader");
  }

  function showBookDetails(book: Book) {
    setSelectedBook(book);
    setTab("discover");
    requestAnimationFrame(() => document.getElementById("book-details")?.scrollIntoView({ block: "center" }));
  }

  function closeMenu() {
    if (!menuOpen) return;
    setMenuOpen(false);
    menuButtonRef.current?.focus();
  }

  function goToTab(next: ViewTab) {
    setTab(next);
    closeMenu();
  }

  const isLibrarianOrAdmin = user?.role === "librarian" || user?.role === "admin";

  // Below 880px the full navigation no longer fits beside the brand, so signed-in users get a menu.
  const navItemSize = "min-h-11 px-3 py-1.5 min-[880px]:min-h-0";
  const navTabClass = (target: ViewTab) =>
    `rounded text-left min-[880px]:text-center ${navItemSize} ${tab === target ? "bg-indigo-600 text-white" : "text-slate-300 hover:bg-slate-800"}`;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header
        className="border-b border-slate-800 bg-slate-900/80 backdrop-blur"
        onKeyDown={(e) => {
          if (e.key === "Escape") closeMenu();
        }}
      >
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-1.5 gap-y-3 px-4 py-3 min-[880px]:flex-nowrap min-[880px]:gap-0 min-[880px]:py-4">
          <div className="flex flex-1 flex-wrap items-center gap-x-2 min-[880px]:block min-[880px]:flex-initial">
            <span className="whitespace-nowrap text-lg font-semibold tracking-tight text-indigo-400 min-[880px]:whitespace-normal">
              ReadSphere AI
            </span>
            <span className="whitespace-nowrap rounded bg-slate-800 px-2 py-0.5 text-xs text-slate-300 min-[880px]:ml-2 min-[880px]:whitespace-normal">
              Digital Library v1
            </span>
          </div>
          {user && (
            <button
              ref={menuButtonRef}
              type="button"
              aria-expanded={menuOpen}
              aria-controls="primary-nav"
              onClick={() => setMenuOpen((open) => !open)}
              className={`min-h-11 rounded border border-slate-700 px-3 text-sm text-slate-300 hover:bg-slate-800 min-[880px]:hidden ${menuOpen ? "bg-slate-800" : ""}`}
            >
              Menu
            </button>
          )}
          <nav
            id="primary-nav"
            aria-label="Primary"
            className={`gap-2 text-sm min-[880px]:flex min-[880px]:w-auto min-[880px]:flex-row min-[880px]:flex-wrap min-[880px]:items-center ${
              user ? `w-full flex-col ${menuOpen ? "flex" : "hidden"}` : "flex items-center"
            }`}
          >
            <button
              type="button"
              onClick={() => goToTab("discover")}
              className={navTabClass("discover")}
            >
              Discover
            </button>
            {user && (
              <button
                type="button"
                onClick={() => {
                  void loadUser(token);
                  goToTab("library");
                }}
                className={navTabClass("library")}
              >
                My Library
              </button>
            )}
            {isLibrarianOrAdmin && (
              <button
                type="button"
                onClick={() => goToTab("librarian")}
                className={navTabClass("librarian")}
              >
                Librarian
              </button>
            )}
            {user ? (
              <>
                <button
                  type="button"
                  onClick={() => goToTab("profile")}
                  className={navTabClass("profile")}
                >
                  {user.display_name} ({user.role})
                </button>
                <button
                  type="button"
                  onClick={() => {
                    closeMenu();
                    void handleLogout();
                  }}
                  className={`rounded border border-slate-700 text-left text-slate-300 hover:bg-slate-800 min-[880px]:text-center ${navItemSize}`}
                >
                  Sign out
                </button>
              </>
            ) : (
              <button
                type="button"
                onClick={() => setTab("auth")}
                className={`rounded bg-indigo-600 text-white hover:bg-indigo-500 ${navItemSize}`}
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

            {books.length > 0 && (
              <div className="mt-6 flex flex-col items-center gap-2">
                <p className="text-xs text-slate-400" role="status">
                  Showing {books.length} of {booksTotal} {booksTotal === 1 ? "book" : "books"}
                </p>
                {books.length < booksTotal && (
                  <button
                    type="button"
                    onClick={() => void loadMoreBooks()}
                    disabled={loadingMore}
                    className="min-h-11 rounded bg-slate-800 px-4 text-sm hover:bg-slate-700 disabled:cursor-not-allowed disabled:text-slate-500"
                  >
                    {loadingMore
                      ? "Loading more..."
                      : `Load ${Math.min(PAGE_SIZE, booksTotal - books.length)} more`}
                  </button>
                )}
              </div>
            )}

            {selectedBook && (
              <div id="book-details" className="mt-6 rounded-lg border border-indigo-800 bg-slate-900 p-5">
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
                  {selectedBook.editions[0] && (
                    <NlpInsightsPanel
                      token={token}
                      editionId={selectedBook.editions[0].id}
                      canAnalyze={isLibrarianOrAdmin}
                    />
                  )}
                </div>
              </div>
            )}
          </section>
        )}

        {tab === "library" && user && token && (
          <MyLibrary
            token={token}
            readerName={user.display_name}
            progress={progressList}
            onRead={openEditionInReader}
            onDetails={showBookDetails}
            onBrowse={() => setTab("discover")}
          />
        )}

        {tab === "reader" && token && activeEditionId && (
          <ReaderView
            token={token}
            editionId={activeEditionId}
            startChapter={startChapter}
            backLabel={readerCameFrom === "library" ? "Back to My Library" : "Back to Catalogue"}
            onBack={() => {
              void loadUser(token);
              setTab(readerCameFrom);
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

        {tab === "librarian" && isLibrarianOrAdmin && token && (
          <section className="mx-auto max-w-3xl space-y-6">
            <LibrarianIngestionPanel
              token={token}
              books={books}
              onRefreshBooks={loadBooks}
              onOpenReader={openEditionInReader}
            />
            <div className="rounded-lg border border-slate-800 bg-slate-900 p-6">
              <h1 className="text-xl font-bold">Add Book</h1>
              <form onSubmit={handleCreateBook} className="mt-4 space-y-4">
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
                <p className="text-xs text-slate-400">
                  Full-text chapters require a verified content rights record with documented
                  evidence (licence source, terms, and jurisdiction). Ask an administrator to
                  verify a rights record before attaching an edition and chapters.
                </p>
              </div>
              <button type="submit" className="rounded bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500">
                Save Book
              </button>
            </form>
            <div className="mt-8 border-t border-slate-700 pt-6">
              <h2 className="text-xl font-bold">Import an EPUB</h2>
              <p className="mt-2 text-sm text-slate-400">Import text into a new edition of an existing book. Formatting, images, and the original EPUB are not retained. Maximum file size: 20 MB.</p>
              <form onSubmit={handleEpubImport} className="mt-4 space-y-3">
                <label className="block text-sm">Book
                  <select required value={epubBookId} onChange={e => setEpubBookId(e.target.value)} className="mt-1 w-full rounded border border-slate-700 bg-slate-950 p-2">
                    <option value="">Choose a book</option>
                    {books.map(book => <option key={book.id} value={book.id}>{book.title}</option>)}
                  </select>
                </label>
                <label className="block text-sm">EPUB file<input required type="file" accept=".epub,application/epub+zip" onChange={e => setEpubFile(e.target.files?.[0] ?? null)} className="mt-1 block w-full text-sm" /></label>
                <label className="block text-sm">Rights source<input required value={source} onChange={e => setSource(e.target.value)} className="mt-1 w-full rounded border border-slate-700 bg-slate-950 p-2" /></label>
                <label className="block text-sm">Licence<input required value={licence} onChange={e => setLicence(e.target.value)} className="mt-1 w-full rounded border border-slate-700 bg-slate-950 p-2" /></label>
                <label className="block text-sm">Jurisdiction<input required value={jurisdiction} onChange={e => setJurisdiction(e.target.value)} className="mt-1 w-full rounded border border-slate-700 bg-slate-950 p-2" /></label>
                <label className="block text-sm">Evidence of permission<textarea required value={evidence} onChange={e => setEvidence(e.target.value)} placeholder="Licence URL, terms or grant reference" className="mt-1 w-full rounded border border-slate-700 bg-slate-950 p-2" /></label>
                <label className="block text-sm">Attribution (if required)<input value={attribution} onChange={e => setAttribution(e.target.value)} className="mt-1 w-full rounded border border-slate-700 bg-slate-950 p-2" /></label>
                <label className="flex gap-2 text-sm text-slate-300"><input required type="checkbox" /> I have verified that these terms permit storage, local processing and display in this jurisdiction.</label>
                <button disabled={importing} className="rounded bg-indigo-600 px-4 py-2 text-sm disabled:opacity-50">{importing ? "Importing…" : "Verify rights and import"}</button>
              </form>
            </div>
            </div>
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
                className="min-h-11 rounded bg-slate-800 px-4 py-2 text-sm hover:bg-slate-700"
              >
                Export My Data (JSON)
              </button>
            </div>

            <div className="mt-8 rounded border border-rose-900 bg-rose-950/30 p-4">
              <h2 className="text-sm font-semibold text-rose-200">Delete my account</h2>
              <p className="mt-1 text-xs text-rose-100/80">
                This removes your profile, reading progress, bookmarks, highlights and notes immediately, and
                cannot be undone. Audit entries of your actions are kept with your account id, and catalogue or
                rights records you created stay with the library.{" "}
                <button
                  type="button"
                  onClick={() => void handleExportProfile()}
                  className="underline underline-offset-2 hover:text-rose-50"
                >
                  Export your data
                </button>{" "}
                first if you want a copy.
              </p>
              <label className="mt-3 block text-xs text-rose-100/80" htmlFor="delete-account-confirm">
                Type <span className="font-mono font-semibold text-rose-200">DELETE</span> to confirm
              </label>
              <div className="mt-1.5 flex flex-wrap gap-2">
                <input
                  id="delete-account-confirm"
                  value={deleteConfirm}
                  onChange={(e) => setDeleteConfirm(e.target.value)}
                  autoComplete="off"
                  aria-describedby="delete-account-hint"
                  className="min-h-11 flex-1 rounded border border-rose-800 bg-slate-950 px-3 text-sm text-slate-100"
                />
                <button
                  type="button"
                  disabled={deleteConfirm !== "DELETE" || deletingAccount}
                  onClick={() => void handleDeleteAccount()}
                  className="min-h-11 rounded bg-rose-700 px-4 text-sm font-medium text-white hover:bg-rose-600 disabled:cursor-not-allowed disabled:bg-rose-950 disabled:text-rose-300/50"
                >
                  {deletingAccount ? "Deleting..." : "Delete account"}
                </button>
              </div>
              <p id="delete-account-hint" className="mt-2 text-xs text-rose-100/60">
                The button stays disabled until the word above is typed exactly.
              </p>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
export default App;
