import { FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError, listAllBooks, onSessionEnd } from "./api";
import { BookDetails } from "./BookDetails";
import { MyAnnotations, type KeptAnnotations } from "./annotations/MyAnnotations";
import { DeleteAccount } from "./DeleteAccount";
import { LibrarianIngestionPanel } from "./LibrarianIngestionPanel";
import { BookCover } from "./library/BookCover";
import { MyLibrary } from "./library/MyLibrary";
import { coverBooks } from "./library/rackBooks";
import { Notices } from "./Notices";
import { type FoundBooks, OpenLibrary } from "./OpenLibrary";
import { ReaderView } from "./ReaderView";
import { type Route, Link, entryState, lastMovement, navigate, paths, useRoute } from "./router";
import { SignInAgain } from "./SignInAgain";
import type { Book, ReadingProgress, User } from "./types";

const PAGE = 24; // fills rows of two and of three

const PAGE_TITLES: Partial<Record<Route["page"], string>> = {
  discover: "Discover",
  library: "My Library",
  annotations: "My Annotations",
  librarian: "Librarian",
  profile: "Profile",
  "sign-in": "Sign in",
  missing: "Page not found"
};

export function App() {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem("readsphere_token"));
  const [user, setUser] = useState<User | null>(null);
  const userNow = useRef(user);
  userNow.current = user;
  const [accountError, setAccountError] = useState(false);
  /** Set while a reader whose session ended is being asked to sign in again. */
  const [signInAgain, setSignInAgain] = useState<{ answer: (token: string | null) => void } | null>(null);
  /** What My Annotations was showing, so that coming back to it finds it as it was. */
  const keptAnnotations = useRef<KeptAnnotations | null>(null);
  const keptOpenLibrary = useRef<FoundBooks | null>(null);
  const [renewals, setRenewals] = useState(0);
  const route = useRoute();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const mainRef = useRef<HTMLElement>(null);
  /** Title of the book or chapter on screen, reported by the page that fetched it. */
  const [contentTitle, setContentTitle] = useState<{ place: string; title: string } | null>(null);

  const [books, setBooks] = useState<Book[]>([]);
  const covers = useMemo(
    () => coverBooks(books.map((b) => ({ key: b.id, title: b.title, author: b.authors[0]?.name ?? "", subjects: b.subjects }))),
    [books]
  );
  const [booksTotal, setBooksTotal] = useState(0);
  const [moreLoading, setMoreLoading] = useState(false);
  const [moreError, setMoreError] = useState<string | null>(null);
  const booksRequest = useRef(0);
  const gridRef = useRef<HTMLDivElement>(null);
  const [firstNew, setFirstNew] = useState<number | null>(null);
  /** Every book, for librarians to choose from. */
  const [allBooks, setAllBooks] = useState<Book[]>([]);
  const [booksLoading, setBooksLoading] = useState(false);
  const [booksError, setBooksError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState(route.page === "discover" ? route.query : "");
  const [progressList, setProgressList] = useState<ReadingProgress[]>([]);

  const [authMode, setAuthMode] = useState<"login" | "register">("login");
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

  useEffect(() => {
    onSessionEnd(() => {
      // Nothing is open yet when the app starts with an old token, so the usual sign-in form will do.
      if (!userNow.current) return Promise.resolve(null);
      return new Promise((resolve) => setSignInAgain({ answer: resolve }));
    });
  }, []);

  const loadUser = useCallback(async (activeToken: string | null) => {
    setAccountError(false);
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
    } catch (err) {
      if (userNow.current) return;
      if (err instanceof ApiError && err.status === 401) {
        localStorage.removeItem("readsphere_token");
        setToken(null);
        setStatusMessage("Your session has ended. Sign in to carry on.");
      } else {
        setAccountError(true); // a dropped connection is no reason to sign anyone out
      }
    }
  }, []);

  const isLibrarianOrAdmin = user?.role === "librarian" || user?.role === "admin";

  const loadBooks = useCallback(async () => {
    const request = ++booksRequest.current; // only the latest answer counts
    setBooksLoading(true);
    setBooksError(null);
    setMoreLoading(false);
    setMoreError(null);
    try {
      const data = await api.listBooks({ q: searchQuery, include_unpublished: isLibrarianOrAdmin, limit: PAGE }, token);
      if (request !== booksRequest.current) return;
      setBooks(data.items);
      setBooksTotal(data.total);
    } catch (err) {
      if (request !== booksRequest.current) return;
      setBooksError(err instanceof ApiError ? err.message : "Could not load catalogue.");
    }
    setBooksLoading(false);
  }, [searchQuery, token, isLibrarianOrAdmin]);

  async function loadMoreBooks() {
    if (moreLoading || booksLoading) return;
    const request = ++booksRequest.current;
    setMoreLoading(true);
    setMoreError(null);
    try {
      const data = await api.listBooks(
        { q: searchQuery, include_unpublished: isLibrarianOrAdmin, limit: PAGE, offset: books.length },
        token
      );
      if (request !== booksRequest.current) return;
      // A book added since the last page moves the rest along, so one can come round twice.
      const listed = new Set(books.map((b) => b.id));
      const fresh = data.items.filter((b) => !listed.has(b.id));
      setBooks([...books, ...fresh]);
      setBooksTotal(data.items.length ? data.total : books.length);
      if (fresh.length) setFirstNew(books.length);
    } catch (err) {
      if (request !== booksRequest.current) return;
      setMoreError(err instanceof ApiError ? err.message : "Could not load more books. Check your connection.");
    }
    setMoreLoading(false);
  }

  // Carry on from the first of the new books, not from past the last of them.
  useEffect(() => {
    if (firstNew === null) return;
    gridRef.current?.children[firstNew]?.querySelector("a")?.focus({ preventScroll: true });
    setFirstNew(null);
  }, [firstNew]);

  useEffect(() => {
    void loadUser(token);
  }, [token, loadUser]);

  // The catalogue answers without drafts when a session has ended, so librarians get it again once signed in.
  const staffRenewals = isLibrarianOrAdmin ? renewals : 0;
  useEffect(() => {
    void loadBooks();
  }, [loadBooks, staffRenewals]);

  const loadAllBooks = useCallback(async () => {
    if (!token) return;
    try {
      setAllBooks(await listAllBooks(token, true));
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.message : "The list of books could not be loaded. Check your connection.");
    }
  }, [token]);
  const atLibrarian = route.page === "librarian" && isLibrarianOrAdmin;
  useEffect(() => {
    if (atLibrarian) void loadAllBooks();
  }, [atLibrarian, loadAllBooks, staffRenewals]);

  const refreshBooks = async () => {
    await Promise.all([loadBooks(), loadAllBooks()]);
  };

  const isPrivate = ["library", "annotations", "reader", "librarian", "profile"].includes(route.page);
  // A private address opened while signed out asks for sign-in there, then carries on to the page.
  const page = isPrivate && !token ? "sign-in" : route.page;

  useEffect(() => {
    if (route.page === "sign-in" && user) navigate(paths.discover(), { replace: true });
  }, [route.page, user]);

  // Reading moves the saved place, so fetch it again on the way back to the rack.
  const isSignedIn = Boolean(user);
  useEffect(() => {
    if (page === "library" && isSignedIn) void loadUser(token);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- signing in already loads it
  }, [page]);

  // The search is part of the address. Typing updates it once the typing pauses; Back and links set it.
  const addressQuery = route.page === "discover" ? route.query : null;
  useEffect(() => {
    if (addressQuery !== null) setSearchQuery((typed) => (typed.trim() === addressQuery ? typed : addressQuery));
  }, [addressQuery]);
  useEffect(() => {
    if (addressQuery === null || searchQuery.trim() === addressQuery) return;
    const timer = setTimeout(() => navigate(paths.discover(searchQuery), { replace: true }), 400);
    return () => clearTimeout(timer);
  }, [searchQuery, addressQuery]);

  // A new page starts at its top with keyboard focus on its content, as a full page load would.
  // Which chapter or open book is showing is the business of the reader and the rack.
  const place =
    page === "sign-in" ? page : route.page === "book" ? route.bookId : route.page === "reader" ? route.editionId : route.page;
  const lastPlace = useRef<string | null>(null);
  const [hasMoved, setHasMoved] = useState(false);
  useEffect(() => {
    if (lastPlace.current === place) return;
    const arriving = lastPlace.current === null;
    lastPlace.current = place;
    if (arriving) return;
    setHasMoved(true);
    setMenuOpen(false);
    mainRef.current?.focus({ preventScroll: true });
    if (lastMovement() !== "back-forward") window.scrollTo(0, 0);
  }, [place]);

  const reportTitle = useCallback((title: string) => setContentTitle({ place, title }), [place]);
  const pageTitle = PAGE_TITLES[page] ?? (contentTitle?.place === place ? contentTitle.title : "");
  useEffect(() => {
    document.title = pageTitle ? `${pageTitle} | ReadSphere AI` : "ReadSphere AI";
  }, [pageTitle]);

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
      setStatusMessage(null);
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
    leaveAccount();
  }

  function leaveAccount(farewell: string | null = null) {
    localStorage.removeItem("readsphere_token");
    keptAnnotations.current = null;
    keptOpenLibrary.current = null;
    setToken(null);
    setUser(null);
    setStatusMessage(farewell);
    setErrorMessage(null);
    navigate(paths.discover());
  }

  function answerSignIn(fresh: string | null) {
    if (fresh) {
      localStorage.setItem("readsphere_token", fresh); // for the next visit; this page keeps its own
      setRenewals((n) => n + 1);
    }
    signInAgain?.answer(fresh);
    setSignInAgain(null);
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
      navigate(paths.discover());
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
      await refreshBooks();
    } catch (err) {
      const detail = err instanceof ApiError ? err.message : "Import failed.";
      setErrorMessage(`${detail}${editionId ? ` An empty edition was created (${editionId}); contact an administrator before retrying.` : ""}`);
    } finally {
      setImporting(false);
    }
  }

  async function handleExportProfile() {
    if (!token) return;
    setErrorMessage(null);
    let exported: Record<string, unknown>;
    try {
      exported = await api.exportMe(token);
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.message : "Your data could not be exported. Check your connection and try again.");
      return;
    }
    const blob = new Blob([JSON.stringify(exported, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "readsphere-personal-data.json";
    link.click();
    URL.revokeObjectURL(url);
  }

  function closeMenu() {
    if (!menuOpen) return;
    setMenuOpen(false);
    menuButtonRef.current?.focus();
  }

  // Below 1024px the full navigation no longer fits beside the brand, so signed-in users get a menu.
  const navItemSize = "min-h-11 px-3 py-1.5 min-[1024px]:min-h-0";
  const navLinkClass = (target: Route["page"]) =>
    `flex items-center rounded ${navItemSize} ${route.page === target ? "bg-ink text-white" : "text-ink hover:bg-bright-strong"}`;

  const navLink = (target: Route["page"], href: string, label: string) => (
    <Link
      href={href}
      onFollow={closeMenu}
      aria-current={route.page === target ? "page" : undefined}
      className={navLinkClass(target)}
    >
      {label}
    </Link>
  );

  return (
    <div className="min-h-screen bg-page text-ink">
      <a
        href="#main"
        onClick={(e) => {
          e.preventDefault();
          mainRef.current?.focus();
        }}
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-3 focus:z-50 focus:rounded focus:bg-action focus:px-4 focus:py-2.5 focus:text-sm focus:font-medium focus:text-white"
      >
        Skip to content
      </a>
      <p role="status" className="sr-only">
        {hasMoved ? pageTitle : ""}
      </p>
      <header
        className="bg-bright text-ink"
        onKeyDown={(e) => {
          if (e.key === "Escape") closeMenu();
        }}
      >
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-1.5 gap-y-3 px-4 py-3 min-[1024px]:flex-nowrap min-[1024px]:gap-0 min-[1024px]:py-4">
          <div className="flex flex-1 flex-wrap items-center gap-x-2 min-[1024px]:block min-[1024px]:flex-initial">
            <span className="whitespace-nowrap text-lg font-book font-bold tracking-tight min-[1024px]:whitespace-normal">
              ReadSphere AI
            </span>
            <span className="whitespace-nowrap rounded bg-bright-strong px-2 py-0.5 text-xs min-[1024px]:ml-2 min-[1024px]:whitespace-normal">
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
              className={`min-h-11 rounded border border-ink px-3 text-sm hover:bg-bright-strong min-[1024px]:hidden ${menuOpen ? "bg-bright-strong" : ""}`}
            >
              Menu
            </button>
          )}
          <nav
            id="primary-nav"
            aria-label="Primary"
            className={`gap-2 text-sm min-[1024px]:flex min-[1024px]:w-auto min-[1024px]:flex-row min-[1024px]:flex-wrap min-[1024px]:items-center ${
              user ? `w-full flex-col ${menuOpen ? "flex" : "hidden"}` : "flex items-center"
            }`}
          >
            {navLink("discover", paths.discover(), "Discover")}
            {user && navLink("library", paths.library(), "My Library")}
            {user && navLink("annotations", paths.annotations(), "My Annotations")}
            {isLibrarianOrAdmin && navLink("librarian", paths.librarian, "Librarian")}
            {user ? (
              <>
                {navLink("profile", paths.profile, `${user.display_name} (${user.role})`)}
                <button
                  type="button"
                  onClick={() => {
                    closeMenu();
                    void handleLogout();
                  }}
                  className={`rounded border border-ink text-left hover:bg-bright-strong min-[1024px]:text-center ${navItemSize}`}
                >
                  Sign out
                </button>
              </>
            ) : (
              !token && (
                <Link
                  href={paths.signIn}
                  aria-current={route.page === "sign-in" ? "page" : undefined}
                  className={`flex items-center rounded bg-ink text-white hover:bg-soft ${navItemSize}`}
                >
                  Sign in
                </Link>
              )
            )}
          </nav>
        </div>
      </header>

      <main id="main" ref={mainRef} tabIndex={-1} className="mx-auto max-w-6xl px-4 py-8">
        <Notices status={statusMessage} error={errorMessage} />
        {accountError && (
          <div role="alert" className="mb-4 rounded border border-bad-line bg-bad-wash p-4 text-sm text-bad">
            <p>Your account could not be loaded. You are still signed in.</p>
            <button
              type="button"
              onClick={() => void loadUser(token)}
              className="mt-3 min-h-11 rounded bg-bad px-4 text-white hover:bg-bad-strong"
            >
              Try again
            </button>
          </div>
        )}

        {page === "discover" && (
          <section aria-labelledby="catalogue-heading">
            <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h1 id="catalogue-heading" className="text-2xl font-bold">
                  Rights-Aware Book Catalogue
                </h1>
                <p className="text-sm text-muted">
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
                  className="min-w-0 rounded border border-edge bg-panel px-3 py-2 text-sm text-ink placeholder-muted"
                />
                <button
                  type="button"
                  onClick={() => void loadBooks()}
                  className="rounded bg-sunken px-3 py-2 text-sm hover:bg-press"
                >
                  Refresh
                </button>
              </div>
            </div>

            <p role="status" className="sr-only">
              {booksLoading || booksError
                ? ""
                : `${books.length < booksTotal ? `${books.length} of ${booksTotal}` : books.length} ${booksTotal === 1 ? "book" : "books"} listed`}
            </p>
            {booksLoading && <p className="text-sm text-muted">Loading catalogue...</p>}
            {booksError && (
              <div role="alert" className="rounded border border-bad-line bg-bad-wash p-4 text-sm text-bad">
                <p>{booksError}</p>
                <button
                  type="button"
                  onClick={() => void loadBooks()}
                  className="mt-2 rounded bg-bad px-3 py-1 text-xs text-white"
                >
                  Retry
                </button>
              </div>
            )}
            {!booksLoading && !booksError && books.length === 0 && (
              <div className="rounded border border-line bg-panel p-8 text-center text-sm text-muted">
                No books match your query yet. Sign in as a librarian to add authorized catalogue records.
              </div>
            )}

            <div ref={gridRef} className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {books.map((book, index) => (
                <article
                  key={book.id}
                  className="flex flex-col justify-between rounded-lg border border-line bg-panel p-4"
                >
                  <div className="flex gap-4">
                    <BookCover book={covers[index]} coverId={book.open_library_cover} />
                    <div className="min-w-0 flex-1">
                      <div className="mb-1 flex items-center justify-between text-xs text-muted">
                        <span className="uppercase">{book.language}</span>
                        <span className="rounded bg-sunken px-2 py-0.5">{book.publication_status}</span>
                      </div>
                      <h2 className="break-words text-lg font-semibold leading-snug">{book.title}</h2>
                      {book.authors.length > 0 && (
                        <p className="mt-1 text-sm text-soft">{book.authors.map((a) => a.name).join(", ")}</p>
                      )}
                      {book.description && (
                        <p className="mt-2 line-clamp-3 text-sm text-muted">{book.description}</p>
                      )}
                    </div>
                  </div>
                  <div className="mt-4 flex items-center justify-between border-t border-line pt-3 text-xs">
                    <span className="text-muted">{book.editions.length} edition(s)</span>
                    <div className="flex gap-3">
                      {book.editions[0] && (
                        <Link
                          href={paths.reader(book.editions[0].id)}
                          aria-label={`Read ${book.title}`}
                          className="font-medium text-good hover:underline"
                        >
                          Read
                        </Link>
                      )}
                      <Link
                        href={paths.book(book.id)}
                        aria-label={`Details & rights for ${book.title}`}
                        className="text-link hover:underline"
                      >
                        Details & rights
                      </Link>
                    </div>
                  </div>
                </article>
              ))}
            </div>
            {booksTotal > PAGE && books.length > 0 && !booksError && (
              <div className="mt-6 text-center">
                <p className="text-sm text-soft">
                  {books.length < booksTotal ? `Showing ${books.length} of ${booksTotal} books` : `All ${booksTotal} books shown`}
                </p>
                {books.length < booksTotal && (
                  <button
                    type="button"
                    aria-disabled={moreLoading}
                    onClick={() => void loadMoreBooks()}
                    className="mt-3 min-h-11 rounded bg-sunken px-6 text-sm hover:bg-press"
                  >
                    {moreLoading ? "Loading…" : "Show more books"}
                  </button>
                )}
                <div role="alert">{moreError && <p className="mt-2 text-sm text-bad">{moreError}</p>}</div>
              </div>
            )}
            {(user || !token) && (
              <OpenLibrary
                key={user?.id ?? "guest"}
                token={token}
                query={searchQuery}
                canAdd={isLibrarianOrAdmin}
                kept={keptOpenLibrary}
                onAdded={() => void loadBooks()}
              />
            )}
          </section>
        )}

        {route.page === "book" && (
          <BookDetails
            key={route.bookId}
            bookId={route.bookId}
            token={token}
            known={books.find((b) => b.id === route.bookId)}
            catalogueHref={paths.discover(searchQuery)}
            canAnalyze={isLibrarianOrAdmin}
            onTitle={reportTitle}
          />
        )}

        {isPrivate && token && !user && !accountError && page !== "reader" && (
          <p role="status" className="text-sm text-muted">
            Loading your account...
          </p>
        )}

        {route.page === "library" && user && token && (
          <MyLibrary token={token} readerName={user.display_name} progress={progressList} openKey={route.openKey} />
        )}

        {route.page === "annotations" && user && token && (
          <MyAnnotations token={token} show={route.show} addressQuery={route.query} kept={keptAnnotations} />
        )}

        {route.page === "reader" && token && (
          <ReaderView
            key={route.editionId}
            token={token}
            editionId={route.editionId}
            chapter={route.chapter}
            back={
              entryState().from === "library"
                ? { href: paths.library(), label: "Back to My Library" }
                : entryState().from === "annotations"
                  ? { href: keptAnnotations.current?.address ?? paths.annotations(), label: "Back to My Annotations" }
                  : { href: paths.discover(searchQuery), label: "Back to Catalogue" }
            }
            onTitle={reportTitle}
          />
        )}

        {route.page === "missing" && (
          <section className="max-w-prose">
            <h1 className="text-2xl font-bold">Page not found</h1>
            <p className="mt-2 text-sm text-soft">
              Nothing lives at this address. The link may be old, or part of it may be missing.
            </p>
            <Link
              href={paths.discover()}
              className="mt-4 inline-block rounded bg-action px-4 py-2 text-sm font-medium text-white hover:bg-action-strong"
            >
              Go to Discover
            </Link>
          </section>
        )}

        {page === "sign-in" && !user && (
          <section className="mx-auto max-w-md rounded-lg border border-line bg-panel p-6">
            <h1 className="text-xl font-bold">{authMode === "login" ? "Sign in to ReadSphere AI" : "Create Reader Account"}</h1>
            {isPrivate && (
              <p className="mt-2 text-sm text-soft">
                {route.page === "reader" ? "Books open once you are signed in." : "This page opens once you are signed in."}
              </p>
            )}
            <form onSubmit={handleAuthSubmit} className="mt-4 space-y-4">
              {authMode === "register" && (
                <div>
                  <label htmlFor="auth-name" className="block text-sm text-soft">Display Name</label>
                  <input
                    id="auth-name"
                    required
                    minLength={2}
                    value={displayName}
                    onChange={(e) => setDisplayName(e.target.value)}
                    className="mt-1 w-full rounded border border-edge bg-panel px-3 py-2 text-sm"
                  />
                </div>
              )}
              <div>
                <label htmlFor="auth-email" className="block text-sm text-soft">Email</label>
                <input
                  id="auth-email"
                  autoComplete="email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="mt-1 w-full rounded border border-edge bg-panel px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="auth-password" className="block text-sm text-soft">Password</label>
                <input
                  id="auth-password"
                  autoComplete={authMode === "login" ? "current-password" : "new-password"}
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="mt-1 w-full rounded border border-edge bg-panel px-3 py-2 text-sm"
                />
              </div>
              <button type="submit" className="w-full rounded bg-action py-2 text-sm font-medium text-white hover:bg-action-strong">
                {authMode === "login" ? "Sign in" : "Register"}
              </button>
            </form>
            <button
              type="button"
              onClick={() => setAuthMode(authMode === "login" ? "register" : "login")}
              className="mt-4 text-xs text-link hover:underline"
            >
              {authMode === "login" ? "Need an account? Register as Reader" : "Already have an account? Sign in"}
            </button>
          </section>
        )}

        {route.page === "librarian" && user && !isLibrarianOrAdmin && (
          <section className="max-w-prose">
            <h1 className="text-2xl font-bold">For librarians only</h1>
            <p className="mt-2 text-sm text-soft">
              Your account does not have librarian access. An administrator can change that.
            </p>
          </section>
        )}

        {route.page === "librarian" && isLibrarianOrAdmin && token && (
          <section aria-labelledby="librarian-heading" className="mx-auto max-w-3xl space-y-6">
            <h1 id="librarian-heading" className="sr-only">
              Librarian tools
            </h1>
            <LibrarianIngestionPanel
              token={token}
              books={allBooks}
              onRefreshBooks={refreshBooks}
              onOpenReader={(editionId) => navigate(paths.reader(editionId))}
            />
            <div className="rounded-lg border border-line bg-panel p-6">
              <h2 className="text-xl font-bold">Add Book</h2>
              <form onSubmit={handleCreateBook} className="mt-4 space-y-4">
              <div>
                <label htmlFor="new-title" className="block text-sm text-soft">Title</label>
                <input
                  id="new-title"
                  required
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  className="mt-1 w-full rounded border border-edge bg-panel px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="new-author" className="block text-sm text-soft">Primary Author</label>
                <input
                  id="new-author"
                  value={newAuthor}
                  onChange={(e) => setNewAuthor(e.target.value)}
                  className="mt-1 w-full rounded border border-edge bg-panel px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="new-subjects" className="block text-sm text-soft">Subjects (comma-separated)</label>
                <input
                  id="new-subjects"
                  value={newSubjects}
                  onChange={(e) => setNewSubjects(e.target.value)}
                  className="mt-1 w-full rounded border border-edge bg-panel px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="new-description" className="block text-sm text-soft">Description</label>
                <textarea
                  id="new-description"
                  rows={2}
                  value={newDescription}
                  onChange={(e) => setNewDescription(e.target.value)}
                  className="mt-1 w-full rounded border border-edge bg-panel px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="new-status" className="block text-sm text-soft">Publication Status</label>
                <select
                  id="new-status"
                  value={newStatus}
                  onChange={(e) => setNewStatus(e.target.value as "draft" | "published")}
                  className="mt-1 w-full rounded border border-edge bg-panel px-3 py-2 text-sm"
                >
                  <option value="published">Published</option>
                  <option value="draft">Draft</option>
                </select>
              </div>
              <div className="border-t border-line pt-3">
                <p className="text-xs text-muted">
                  Full-text chapters require a verified content rights record with documented
                  evidence (licence source, terms, and jurisdiction). Ask an administrator to
                  verify a rights record before attaching an edition and chapters.
                </p>
              </div>
              <button type="submit" className="rounded bg-action px-4 py-2 text-sm font-medium text-white hover:bg-action-strong">
                Save Book
              </button>
            </form>
            <div className="mt-8 border-t border-line pt-6">
              <h2 className="text-xl font-bold">Import an EPUB</h2>
              <p className="mt-2 text-sm text-muted">Import text into a new edition of an existing book. Formatting, images, and the original EPUB are not retained. Maximum file size: 20 MB.</p>
              <form onSubmit={handleEpubImport} className="mt-4 space-y-3">
                <label className="block text-sm">Book
                  <select required value={epubBookId} onChange={e => setEpubBookId(e.target.value)} className="mt-1 w-full rounded border border-edge bg-panel p-2">
                    <option value="">Choose a book</option>
                    {allBooks.map(book => <option key={book.id} value={book.id}>{book.title}</option>)}
                  </select>
                </label>
                <label className="block text-sm">EPUB file<input required type="file" accept=".epub,application/epub+zip" onChange={e => setEpubFile(e.target.files?.[0] ?? null)} className="mt-1 block w-full text-sm" /></label>
                <label className="block text-sm">Rights source<input required value={source} onChange={e => setSource(e.target.value)} className="mt-1 w-full rounded border border-edge bg-panel p-2" /></label>
                <label className="block text-sm">Licence<input required value={licence} onChange={e => setLicence(e.target.value)} className="mt-1 w-full rounded border border-edge bg-panel p-2" /></label>
                <label className="block text-sm">Jurisdiction<input required value={jurisdiction} onChange={e => setJurisdiction(e.target.value)} className="mt-1 w-full rounded border border-edge bg-panel p-2" /></label>
                <label className="block text-sm">Evidence of permission<textarea required value={evidence} onChange={e => setEvidence(e.target.value)} placeholder="Licence URL, terms or grant reference" className="mt-1 w-full rounded border border-edge bg-panel p-2" /></label>
                <label className="block text-sm">Attribution (if required)<input value={attribution} onChange={e => setAttribution(e.target.value)} className="mt-1 w-full rounded border border-edge bg-panel p-2" /></label>
                <label className="flex gap-2 text-sm text-soft"><input required type="checkbox" /> I have verified that these terms permit storage, local processing and display in this jurisdiction.</label>
                <button disabled={importing} className="rounded bg-action px-4 py-2 text-sm text-white disabled:opacity-50">{importing ? "Importing…" : "Verify rights and import"}</button>
              </form>
            </div>
            </div>
          </section>
        )}

        {route.page === "profile" && user && (
          <section className="mx-auto max-w-xl rounded-lg border border-line bg-panel p-6">
            <h1 className="text-xl font-bold">Profile & Personal Data Control</h1>
            <dl className="mt-4 space-y-2 text-sm">
              <div>
                <dt className="text-muted">Display Name</dt>
                <dd>{user.display_name}</dd>
              </div>
              <div>
                <dt className="text-muted">Email</dt>
                <dd>{user.email}</dd>
              </div>
              <div>
                <dt className="text-muted">Role</dt>
                <dd className="uppercase">{user.role}</dd>
              </div>
            </dl>
            <div className="mt-6 flex gap-3">
              <button
                type="button"
                onClick={() => void handleExportProfile()}
                className="rounded bg-sunken px-4 py-2 text-sm hover:bg-press"
              >
                Export My Data (JSON)
              </button>
            </div>
            {token && (
              <DeleteAccount
                token={token}
                isStaff={isLibrarianOrAdmin}
                onDeleted={() => leaveAccount("Your account and your reading data have been deleted.")}
              />
            )}
          </section>
        )}
      </main>
      {signInAgain && user && <SignInAgain email={user.email} onDone={answerSignIn} />}
    </div>
  );
}
export default App;
