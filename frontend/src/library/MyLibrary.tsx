import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError } from "../api";
import { Link, entryState, navigate, paths } from "../router";
import type { Book, ReaderPayload, ReadingProgress } from "../types";
import { BookRack, RackPlaceholder } from "./BookRack";
import { OpenBook, type ShelfPlace } from "./OpenBook";
import { type RackBook, type ReadingStatus, type StrayBook, FACE_FONTS, fitSpine, sampleBooks, toRackBooks } from "./rackBooks";
import "./library.css";

interface MyLibraryProps {
  token: string;
  readerName: string;
  progress: ReadingProgress[];
  /** The book named in the address, to be shown off its shelf. */
  openKey: string | null;
}

type Filter = "all" | ReadingStatus;

const FILTERS: [Filter, string][] = [
  ["all", "All"],
  ["reading", "Reading"],
  ["unread", "Not started"],
  ["finished", "Finished"]
];

const PAGE = 100;

const read = (editionId: string, chapter?: number) =>
  navigate(paths.reader(editionId, chapter), { state: { from: "library", saveChapter: chapter !== undefined } });

/** Titles are measured to fit their spines, so the lettering has to be there first. Never wait long for it. */
function loadLettering(): Promise<unknown> {
  const fonts = Promise.allSettled(Object.values(FACE_FONTS).map((font) => document.fonts.load(font)));
  return Promise.race([fonts, new Promise((r) => setTimeout(r, 1500))]);
}

async function loadCatalogue(token: string): Promise<Book[]> {
  const first = await api.listBooks({ limit: PAGE, offset: 0 }, token);
  const items = [...first.items];
  while (items.length < first.total) {
    const next = await api.listBooks({ limit: PAGE, offset: items.length }, token);
    if (next.items.length === 0) break;
    items.push(...next.items);
  }
  return items;
}

export function MyLibrary({ token, readerName, progress, openKey }: MyLibraryProps) {
  const [catalogue, setCatalogue] = useState<Book[] | null>(null);
  const [strays, setStrays] = useState<StrayBook[]>([]);
  const [lost, setLost] = useState(0);
  const [settled, setSettled] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [query, setQuery] = useState("");
  const [taken, setTaken] = useState<RackBook | null>(null);
  const rackRef = useRef<HTMLDivElement>(null);
  const opened = useRef(new Map<string, Promise<ReaderPayload>>());

  const load = useCallback(async () => {
    setError(null);
    setCatalogue(null);
    try {
      const [books] = await Promise.all([loadCatalogue(token), loadLettering()]);
      setCatalogue(books);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The catalogue could not be reached. Check your connection.");
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  const loadPages = useCallback(
    (editionId: string) => {
      const known = opened.current.get(editionId);
      if (known) return known;
      const request = api.openReader(token, editionId);
      opened.current.set(editionId, request);
      request.catch(() => opened.current.delete(editionId));
      return request;
    },
    [token]
  );

  // Started books can leave the catalogue. Ask for each one by name, and count those now closed to this reader.
  useEffect(() => {
    if (!catalogue) return;
    let stopped = false;
    setSettled(false);
    const listed = new Set(catalogue.flatMap((b) => b.editions.map((e) => e.id)));
    const missing = progress.filter((p) => !listed.has(p.edition_id));
    void Promise.allSettled(missing.map((p) => loadPages(p.edition_id))).then((results) => {
      if (stopped) return;
      const found: StrayBook[] = [];
      results.forEach((r, i) => {
        if (r.status === "fulfilled") {
          found.push({ progress: missing[i], title: r.value.book_title, editionLabel: r.value.edition_label });
        }
      });
      setStrays(found);
      setLost(missing.length - found.length);
      setSettled(true);
    });
    return () => {
      stopped = true;
    };
  }, [catalogue, progress, loadPages]);

  const empty = catalogue !== null && catalogue.length === 0 && strays.length === 0;
  const books = useMemo(
    () => (catalogue === null ? [] : empty ? sampleBooks() : toRackBooks(catalogue, progress, strays)),
    [catalogue, empty, progress, strays]
  );

  const wanted = query.trim().toLocaleLowerCase();
  const matching = wanted
    ? books.filter((b) => `${b.title} ${b.author}`.toLocaleLowerCase().includes(wanted))
    : books;
  const shown = filter === "all" ? matching : matching.filter((b) => b.status === filter);
  const count = (f: Filter) => (f === "all" ? matching.length : matching.filter((b) => b.status === f).length);
  const current = books.find((b) => b.status === "reading" && b.editionId);

  const buttonFor = useCallback(
    (key: string) => rackRef.current?.querySelector<HTMLButtonElement>(`[data-book="${CSS.escape(key)}"]`) ?? null,
    []
  );

  const findPlace = useCallback((): ShelfPlace | null => {
    const button = taken && buttonFor(taken.key);
    if (!taken || !button) return null;
    const fitted = fitSpine(taken, button.dataset.rack ? Number(button.dataset.rack) : 262);
    return { rect: button.getBoundingClientRect(), faceOut: button.classList.contains("is-faced"), fit: fitted };
  }, [buttonFor, taken]);

  // The address says which book is out. A book on its way back stays drawn until it reaches the shelf.
  const wantedBook = openKey ? books.find((b) => b.key === openKey) : undefined;
  const addressKey = useRef(openKey);
  const putAway = useRef<string | null>(null);
  useEffect(() => {
    addressKey.current = openKey;
    if (openKey !== putAway.current) putAway.current = null;
    if (wantedBook && !putAway.current) setTaken((now) => (now?.key === wantedBook.key ? now : wantedBook));
  }, [openKey, wantedBook]);

  const returned = useRef<string | null>(null);
  const onClosed = useCallback(() => {
    const key = taken?.key ?? null;
    returned.current = key;
    setTaken(null);
    if (!key || addressKey.current !== key) return; // Back was pressed, so the address has moved already
    putAway.current = key;
    if (entryState().overRack) window.history.back();
    else navigate(paths.library(), { replace: true });
  }, [taken]);

  useEffect(() => {
    if (taken || !returned.current) return;
    buttonFor(returned.current)?.focus({ preventScroll: true });
    returned.current = null;
  }, [taken, buttonFor]);

  return (
    <section aria-labelledby="library-heading" className="library">
      <h1 id="library-heading" className="text-2xl font-bold">
        My Library
      </h1>
      <p className="mt-1 text-sm text-slate-400">Your reading history and annotations are private by default.</p>

      {error ? (
        <div role="alert" className="mt-6 rounded border border-rose-800 bg-rose-950/50 p-4 text-sm text-rose-200">
          <p>{error}</p>
          <button type="button" onClick={() => void load()} className="mt-3 min-h-11 rounded bg-rose-800 px-4 text-white hover:bg-rose-700">
            Try again
          </button>
        </div>
      ) : (
        <>
          {empty && (
            <p className="mt-6 max-w-prose text-slate-200">
              The catalogue is empty, so these are sample titles. You can take them down and handle them, but there is nothing inside to read yet.
            </p>
          )}
          {current?.editionId && (
            <p className="mt-6 flex flex-wrap items-center gap-x-4 gap-y-2 text-slate-200">
              <span>
                You were reading <strong className="font-semibold text-slate-50">{current.title}</strong>
                {current.chapter ? `, chapter ${current.chapter}` : ""}.
              </span>
              <Link
                href={paths.reader(current.editionId)}
                state={{ from: "library" }}
                className="flex min-h-11 items-center rounded bg-indigo-600 px-4 text-sm font-medium text-white hover:bg-indigo-500"
              >
                Resume
              </Link>
            </p>
          )}

          {catalogue !== null && !empty && (
            <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
              <div role="group" aria-label="Show books" className="flex flex-wrap gap-1 text-sm">
                {FILTERS.map(([value, label]) => (
                  <button
                    key={value}
                    type="button"
                    aria-pressed={filter === value}
                    onClick={() => setFilter(value)}
                    className={`min-h-11 rounded px-2 sm:px-3 ${filter === value ? "bg-slate-700 text-white" : "text-slate-300 hover:bg-slate-800"}`}
                  >
                    {label} <span className="tabular-nums text-slate-300">{count(value)}</span>
                  </button>
                ))}
              </div>
              <input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Find by title or author"
                aria-label="Find a book on the rack"
                className="min-h-11 w-full rounded border border-slate-700 bg-slate-900 px-3 text-sm text-slate-100 placeholder-slate-400 sm:w-64"
              />
            </div>
          )}

          {openKey && !wantedBook && settled && (
            <p role="status" className="mt-4 text-sm text-amber-200">
              The book in this link is not on your rack. It may have been withdrawn.
            </p>
          )}

          <div className="mt-5" ref={rackRef}>
            {catalogue === null ? (
              <RackPlaceholder />
            ) : shown.length > 0 ? (
              <BookRack books={shown} takenKey={taken?.key ?? null} onPick={(book) => navigate(paths.library(book.key), { state: { overRack: true } })} />
            ) : (
              <div className="rounded border border-slate-800 bg-slate-900 p-6 text-sm text-slate-300">
                <p>{wanted ? `No books here match “${query.trim()}”.` : "No books here yet."}</p>
                <button
                  type="button"
                  onClick={() => {
                    setFilter("all");
                    setQuery("");
                  }}
                  className="mt-3 min-h-11 rounded bg-slate-800 px-4 text-white hover:bg-slate-700"
                >
                  Show all books
                </button>
              </div>
            )}
          </div>
          {lost > 0 && (
            <p className="mt-4 text-sm text-slate-400">
              {lost === 1 ? "1 book you started is" : `${lost} books you started are`} no longer available to read.
            </p>
          )}
        </>
      )}

      {taken && (
        <OpenBook
          key={taken.key}
          book={taken}
          readerName={readerName}
          findPlace={findPlace}
          loadPages={loadPages}
          onClosed={onClosed}
          recalled={openKey !== taken.key}
          onRead={read}
          onDetails={(book) => book.record && navigate(paths.book(book.record.id))}
          onBrowse={() => navigate(paths.discover())}
        />
      )}
    </section>
  );
}
