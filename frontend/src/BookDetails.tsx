import { useCallback, useEffect, useMemo, useState } from "react";
import { api, ApiError } from "./api";
import { BookCover } from "./library/BookCover";
import { coverBooks } from "./library/rackBooks";
import { NlpInsightsPanel } from "./NlpInsightsPanel";
import { openLibraryPage } from "./OpenLibrary";
import { Link, paths } from "./router";
import type { Book } from "./types";

interface BookDetailsProps {
  bookId: string;
  token: string | null;
  /** The book, when the catalogue has already fetched it. */
  known: Book | undefined;
  catalogueHref: string;
  canAnalyze: boolean;
  onTitle: (title: string) => void;
}

/** One book with its editions and rights, at an address that can be shared. */
export function BookDetails({ bookId, token, known, catalogueHref, canAnalyze, onTitle }: BookDetailsProps) {
  const [fetched, setFetched] = useState<Book | null>(null);
  const [problem, setProblem] = useState<{ text: string; retry: boolean } | null>(null);
  const book = known ?? fetched;

  const load = useCallback(async () => {
    setProblem(null);
    try {
      setFetched(await api.getBook(bookId, token));
    } catch (err) {
      const absent = err instanceof ApiError && err.status === 404;
      setProblem({
        text: absent
          ? "This book is not in the catalogue. It may have been withdrawn, or the link may be wrong."
          : err instanceof ApiError
            ? err.message
            : "The book could not be fetched. Check your connection.",
        retry: !absent
      });
    }
  }, [bookId, token]);

  const cover = useMemo(
    () =>
      book &&
      coverBooks([{ key: book.id, title: book.title, author: book.authors[0]?.name ?? "", subjects: book.subjects }])[0],
    [book]
  );

  const isKnown = Boolean(known);
  useEffect(() => {
    if (!isKnown) void load();
  }, [isKnown, load]);

  const title = book?.title ?? (problem ? "Book not found" : null);
  useEffect(() => {
    if (title) onTitle(title);
  }, [title, onTitle]);

  const back = (
    <Link href={catalogueHref} className="mb-3 inline-block text-sm text-link hover:underline">
      ← Back to Catalogue
    </Link>
  );

  if (!book || !cover) {
    return (
      <section>
        {back}
        {problem ? (
          <div role="alert" className="rounded-lg border border-warn-line bg-warn-wash p-6">
            <h1 className="text-lg font-semibold text-warn">Book not available</h1>
            <p className="mt-2 text-sm text-warn">{problem.text}</p>
            {problem.retry && (
              <button type="button" onClick={() => void load()} className="mt-4 rounded bg-sunken px-4 py-2 text-sm hover:bg-press">
                Try again
              </button>
            )}
          </div>
        ) : (
          <p role="status" className="text-sm text-muted">
            Loading book...
          </p>
        )}
      </section>
    );
  }

  return (
    <section aria-labelledby="book-heading">
      {back}
      <div id="book-details" className="rounded-lg border border-line bg-panel p-5">
        <div className="flex gap-5">
          <BookCover book={cover} coverId={book.open_library_cover} />
          <div className="min-w-0 flex-1">
            <h1 id="book-heading" className="break-words text-2xl font-bold">
              {book.title}
            </h1>
            {book.subtitle && <p className="mt-1 text-soft">{book.subtitle}</p>}
            {book.authors.length > 0 && <p className="mt-1 text-sm text-soft">{book.authors.map((a) => a.name).join(", ")}</p>}
          </div>
        </div>
        {book.description && <p className="mt-4 max-w-prose text-sm text-soft">{book.description}</p>}
        <p className="mt-3 text-sm text-muted">
          Subjects: {book.subjects.length ? book.subjects.join(", ") : "None recorded"}
        </p>
        {book.open_library_id && (
          <p className="mt-3 text-sm text-muted">
            Details from Open Library.{" "}
            <a
              href={openLibraryPage(book.open_library_id)}
              target="_blank"
              rel="noreferrer"
              className="inline-block py-1 font-medium text-link underline underline-offset-2"
            >
              Find a copy at Open Library<span className="sr-only"> (opens in a new tab)</span>
            </a>
          </p>
        )}
        <div className="mt-5 space-y-2 text-sm">
          <h2 className="font-semibold text-ink">Editions & Rights Status</h2>
          {book.editions.length === 0 ? (
            <p className="text-muted">No editions attached yet (metadata-only record).</p>
          ) : (
            book.editions.map((ed) => (
              <div
                key={ed.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded border border-line bg-page p-3"
              >
                <div>
                  <div className="font-medium">
                    {ed.edition_label ?? "Standard Edition"} ({ed.format_type})
                  </div>
                  <div className="text-xs text-muted">
                    Rights:{" "}
                    {ed.rights
                      ? `${ed.rights.licence_name} (${ed.rights.jurisdiction}) — status: ${ed.rights.verification_status}`
                      : "No rights record attached"}
                  </div>
                </div>
                <Link
                  href={paths.reader(ed.id)}
                  className="rounded bg-action px-3 py-1.5 text-xs text-white hover:bg-action-strong"
                >
                  Open in Reader
                </Link>
              </div>
            ))
          )}
          {book.editions[0] && <NlpInsightsPanel token={token} editionId={book.editions[0].id} canAnalyze={canAnalyze} />}
        </div>
      </div>
    </section>
  );
}
