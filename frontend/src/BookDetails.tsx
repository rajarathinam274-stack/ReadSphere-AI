import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "./api";
import { NlpInsightsPanel } from "./NlpInsightsPanel";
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

  const isKnown = Boolean(known);
  useEffect(() => {
    if (!isKnown) void load();
  }, [isKnown, load]);

  const title = book?.title ?? (problem ? "Book not found" : null);
  useEffect(() => {
    if (title) onTitle(title);
  }, [title, onTitle]);

  const back = (
    <Link href={catalogueHref} className="mb-3 inline-block text-sm text-indigo-400 hover:underline">
      ← Back to Catalogue
    </Link>
  );

  if (!book) {
    return (
      <section>
        {back}
        {problem ? (
          <div role="alert" className="rounded-lg border border-amber-800 bg-amber-950/40 p-6">
            <h1 className="text-lg font-semibold text-amber-200">Book not available</h1>
            <p className="mt-2 text-sm text-amber-100/90">{problem.text}</p>
            {problem.retry && (
              <button type="button" onClick={() => void load()} className="mt-4 rounded bg-slate-800 px-4 py-2 text-sm hover:bg-slate-700">
                Try again
              </button>
            )}
          </div>
        ) : (
          <p role="status" className="text-sm text-slate-400">
            Loading book...
          </p>
        )}
      </section>
    );
  }

  return (
    <section aria-labelledby="book-heading">
      {back}
      <div id="book-details" className="rounded-lg border border-slate-800 bg-slate-900 p-5">
        <h1 id="book-heading" className="text-2xl font-bold">
          {book.title}
        </h1>
        {book.authors.length > 0 && <p className="mt-1 text-sm text-indigo-300">{book.authors.map((a) => a.name).join(", ")}</p>}
        {book.description && <p className="mt-3 max-w-prose text-sm text-slate-300">{book.description}</p>}
        <p className="mt-3 text-sm text-slate-400">
          Subjects: {book.subjects.length ? book.subjects.join(", ") : "None recorded"}
        </p>
        <div className="mt-5 space-y-2 text-sm">
          <h2 className="font-semibold text-slate-200">Editions & Rights Status</h2>
          {book.editions.length === 0 ? (
            <p className="text-slate-400">No editions attached yet (metadata-only record).</p>
          ) : (
            book.editions.map((ed) => (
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
                <Link
                  href={paths.reader(ed.id)}
                  className="rounded bg-indigo-600 px-3 py-1.5 text-xs text-white hover:bg-indigo-500"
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
