import { type MutableRefObject, useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError } from "./api";
import { BookCover } from "./library/BookCover";
import { coverBooks } from "./library/rackBooks";
import { Link, paths } from "./router";
import type { OpenLibraryBook } from "./types";

export const openLibraryPage = (workId: string) => `https://openlibrary.org/works/${encodeURIComponent(workId)}`;

const ACCESS = {
  free: "Read free at Open Library",
  borrow: "Borrow at Open Library",
  none: "See it at Open Library"
};

export interface FoundBooks {
  query: string;
  items: OpenLibraryBook[];
  total: number;
  page: number;
  hasMore: boolean;
}

interface OpenLibraryProps {
  token: string | null;
  /** The words in the search box. */
  query: string;
  canAdd: boolean;
  /** The last results, so that coming back from a book finds them as they were. */
  kept: MutableRefObject<FoundBooks | null>;
  onAdded: () => void;
}

/** Books beyond this library's own catalogue. Asked for each time, because the words go to another service. */
export function OpenLibrary({ token, query, canAdd, kept, onAdded }: OpenLibraryProps) {
  const words = query.trim().replace(/\s+/g, " ").slice(0, 200);
  const [found, setFoundNow] = useState(kept.current);
  const [busy, setBusy] = useState<"search" | "more" | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [adding, setAdding] = useState<string | null>(null);
  const [addProblem, setAddProblem] = useState<{ id: string; text: string } | null>(null);
  const [added, setAdded] = useState("");
  const [focusOn, setFocusOn] = useState<{ index: number; link: "first" | "record" } | null>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const latest = useRef(0);
  const covers = useMemo(
    () => coverBooks((found?.items ?? []).map((b) => ({ key: b.id, title: b.title, author: b.authors[0] ?? "", subjects: [] }))),
    [found]
  );

  const setFound = (next: FoundBooks | null) => {
    kept.current = next;
    setFoundNow(next);
  };
  useEffect(() => () => void latest.current++, []); // an answer that comes after leaving is dropped

  // Keyboard focus stays with the list when the button that was pressed goes away.
  useEffect(() => {
    if (!focusOn) return;
    const card = listRef.current?.children[focusOn.index];
    card?.querySelector<HTMLElement>(focusOn.link === "record" ? "[data-record]" : "a")?.focus({ preventScroll: focusOn.link === "first" });
    setFocusOn(null);
  }, [focusOn]);

  async function look(more: boolean) {
    if (!token || busy) return;
    const request = ++latest.current;
    const asked = more && found ? found.query : words;
    const page = more && found ? found.page + 1 : 1;
    setBusy(more ? "more" : "search");
    setProblem(null);
    setAddProblem(null);
    setAdded("");
    try {
      const answer = await api.searchOpenLibrary(token, asked, page);
      if (request !== latest.current) return;
      const before = more && found ? found.items : [];
      const listed = new Set(before.map((b) => b.id));
      const fresh = answer.items.filter((b) => !listed.has(b.id));
      setFound({ query: asked, items: [...before, ...fresh], total: answer.total, page, hasMore: answer.has_more });
      if (more && fresh.length) setFocusOn({ index: before.length, link: "first" });
    } catch (err) {
      if (request !== latest.current) return;
      setProblem(err instanceof ApiError ? err.message : "The search could not be sent. Check your connection and try again.");
    }
    setBusy(null);
  }

  async function add(book: OpenLibraryBook, index: number) {
    if (!token || adding) return;
    setAdding(book.id);
    setAddProblem(null);
    setAdded("");
    try {
      const record = await api.addFromOpenLibrary(token, book.id);
      const now = kept.current;
      if (now) setFound({ ...now, items: now.items.map((b) => (b.id === book.id ? { ...b, book_id: record.id } : b)) });
      setAdded(`${book.title} added to the catalogue.`);
      setFocusOn({ index, link: "record" });
      onAdded();
    } catch (err) {
      const text = err instanceof ApiError ? err.message : "The book could not be added. Check your connection and try again.";
      setAddProblem({ id: book.id, text });
    }
    setAdding(null);
  }

  const canLook = words.length >= 2 && found?.query !== words;
  return (
    <section aria-labelledby="open-library-heading" className="mt-10 border-t border-line pt-8">
      <h2 id="open-library-heading" className="text-xl font-bold">
        More books from Open Library
      </h2>
      {!token ? (
        <p className="mt-2 max-w-prose text-sm text-soft">
          <Link href={paths.signIn} className="font-medium text-link underline underline-offset-2">
            Sign in
          </Link>{" "}
          to look for books beyond this catalogue.
        </p>
      ) : (
        <>
          <p className="mt-2 max-w-prose text-sm text-soft">
            {words.length >= 2
              ? "Open Library is a free catalogue run by the Internet Archive. It is sent your search words and nothing about you."
              : "To look beyond this catalogue, type a title or an author in the search box at the top of this page."}
          </p>
          {(canLook || busy === "search") && (
            <button
              type="button"
              aria-disabled={busy !== null}
              onClick={() => void look(false)}
              className="mt-4 min-h-11 max-w-full break-words rounded bg-action px-5 py-2 text-left text-sm font-medium text-white hover:bg-action-strong"
            >
              {busy === "search" ? "Searching Open Library…" : `Search Open Library for “${words}”`}
            </button>
          )}
        </>
      )}
      <div role="alert">
        {problem && <p className="mt-4 rounded border border-bad-line bg-bad-wash p-3 text-sm text-bad">{problem}</p>}
      </div>
      <p role="status" className={found && token ? "mt-6 break-words text-sm text-soft" : "sr-only"}>
        {token &&
          found &&
          (found.items.length
            ? `Showing ${found.items.length} of ${found.total.toLocaleString("en-GB")} ${found.total === 1 ? "book" : "books"} for “${found.query}”.`
            : `Open Library has nothing for “${found.query}”. Try fewer words, or only the author's surname.`)}
      </p>
      <p role="status" className="sr-only">
        {added}
      </p>

      {token && found && found.items.length > 0 && (
        <ul ref={listRef} className="mt-4 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {found.items.map((book, index) => (
            <li key={book.id} className="flex gap-4 rounded-lg border border-line bg-panel p-4">
              <BookCover book={covers[index]} coverId={book.cover} />
              <div className="flex min-w-0 flex-1 flex-col">
                <h3 className="break-words font-book font-semibold leading-snug">{book.title}</h3>
                {book.authors.length > 0 && <p className="mt-1 break-words text-sm text-soft">{book.authors.join(", ")}</p>}
                {book.first_published !== null && <p className="mt-1 text-xs text-muted">First published {book.first_published}</p>}
                <div className="mt-auto flex flex-col items-start pt-2 text-sm">
                  <a
                    href={openLibraryPage(book.id)}
                    target="_blank"
                    rel="noreferrer"
                    aria-label={`${ACCESS[book.access]}: ${book.title} (opens in a new tab)`}
                    className="flex min-h-11 items-center font-medium text-link underline-offset-2 hover:underline"
                  >
                    {ACCESS[book.access]}
                  </a>
                  {book.book_id ? (
                    <Link
                      href={paths.book(book.book_id)}
                      data-record
                      aria-label={`In this catalogue: ${book.title}`}
                      className="flex min-h-11 items-center font-medium text-good underline-offset-2 hover:underline"
                    >
                      In this catalogue
                    </Link>
                  ) : (
                    canAdd && (
                      <button
                        type="button"
                        aria-disabled={adding !== null}
                        onClick={() => void add(book, index)}
                        className="min-h-11 rounded bg-sunken px-3 hover:bg-press"
                      >
                        {adding === book.id ? "Adding…" : "Add to catalogue"}
                        <span className="sr-only">: {book.title}</span>
                      </button>
                    )
                  )}
                  <div role="alert">{addProblem?.id === book.id && <p className="mt-2 text-bad">{addProblem.text}</p>}</div>
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
      {token && found?.hasMore && (
        <div className="mt-6 text-center">
          <button
            type="button"
            aria-disabled={busy !== null}
            onClick={() => void look(true)}
            className="min-h-11 rounded bg-sunken px-6 text-sm hover:bg-press"
          >
            {busy === "more" ? "Loading…" : "Show more from Open Library"}
          </button>
        </div>
      )}
    </section>
  );
}
