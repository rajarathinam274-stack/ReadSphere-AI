import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "./api";
import { Notices } from "./Notices";
import { Link, entryState, lastMovement, navigate, paths } from "./router";
import type { Chapter, InBookSearchHit, ReaderPayload } from "./types";

interface ReaderViewProps {
  token: string;
  editionId: string;
  /** Chapter number in the address, or null to open at the saved place. */
  chapter: number | null;
  back: { href: string; label: string };
  onTitle: (title: string) => void;
}

const HIGHLIGHT_STYLES: Record<string, string> = {
  amber: "border-amber-600/60 bg-amber-950/40 text-amber-100",
  emerald: "border-emerald-600/60 bg-emerald-950/40 text-emerald-100",
  sky: "border-sky-600/60 bg-sky-950/40 text-sky-100",
  rose: "border-rose-600/60 bg-rose-950/40 text-rose-100"
};

export function ReaderView({ token, editionId, chapter, back, onTitle }: ReaderViewProps) {
  const [data, setData] = useState<ReaderPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [unavailableReason, setUnavailableReason] = useState<string | null>(null);

  const [bookQuery, setBookQuery] = useState("");
  const [searchHits, setSearchHits] = useState<InBookSearchHit[] | null>(null);
  const [searchLoading, setSearchLoading] = useState(false);

  const [bookmarkLabel, setBookmarkLabel] = useState("");
  const [highlightText, setHighlightText] = useState("");
  const [highlightColor, setHighlightColor] = useState<"amber" | "emerald" | "sky" | "rose">("amber");
  const [noteContent, setNoteContent] = useState("");
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionStatus, setActionStatus] = useState<string | null>(null);

  const loadReader = useCallback(async () => {
    setLoading(true);
    setUnavailableReason(null);
    try {
      const res = await api.openReader(token, editionId);
      setData(res);
    } catch (err) {
      setUnavailableReason(
        err instanceof ApiError ? err.message : "This edition is currently unavailable."
      );
    } finally {
      setLoading(false);
    }
  }, [editionId, token]);

  useEffect(() => {
    void loadReader();
  }, [loadReader]);

  const chapters = data?.chapters ?? [];
  const indexOf = (location: string | undefined) =>
    chapters.findIndex((c) => location === `chapter:${c.chapter_number}`);
  const addressIdx = chapter === null ? -1 : indexOf(`chapter:${chapter}`);
  const activeChapterIdx = addressIdx >= 0 ? addressIdx : Math.max(0, indexOf(data?.reading_progress?.location));
  const activeChapter: Chapter | undefined = chapters[activeChapterIdx];
  const activeNumber = activeChapter?.chapter_number;
  const currentLocation = activeChapter ? `chapter:${activeNumber}` : "chapter:1";

  async function handleSaveProgress(chapterIndex: number, quiet = false) {
    if (!data || data.chapters.length === 0) return;
    const ch = data.chapters[chapterIndex];
    const percent = Math.round(((chapterIndex + 1) / data.chapters.length) * 1000) / 10;
    setActionError(null);
    try {
      const saved = await api.saveReadingProgress(token, editionId, {
        location: `chapter:${ch.chapter_number}`,
        progress: percent
      });
      setData((now) => now && { ...now, reading_progress: saved });
      if (!quiet) setActionStatus(`Saved progress at Chapter ${ch.chapter_number} (${percent}%).`);
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Failed to save progress.");
    }
  }

  const headingRef = useRef<HTMLHeadingElement>(null);
  const lastNumber = useRef<number | undefined>(undefined);

  // Put the chapter on screen into the address, and save it if it was chosen inside the app.
  useEffect(() => {
    if (activeNumber === undefined) return;
    const { saveChapter, ...state } = entryState();
    if (addressIdx < 0 || saveChapter) {
      navigate(paths.reader(editionId, activeNumber), { replace: true, state });
    }
    if (addressIdx < 0 && chapter !== null) {
      setActionError(`This book has no chapter ${chapter}, so it is open at chapter ${activeNumber} instead.`);
    }
    // One-chapter books count as finished as soon as they are saved, so opening one saves nothing.
    if (addressIdx >= 0 && saveChapter && chapters.length > 1) {
      const arriving = lastNumber.current === undefined;
      void handleSaveProgress(addressIdx, arriving);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- runs once for each chapter shown
  }, [activeNumber, chapter]);

  // A change of chapter starts at its heading. Back and Forward keep the scroll position they had.
  useEffect(() => {
    const before = lastNumber.current;
    lastNumber.current = activeNumber;
    if (before === undefined || before === activeNumber) return;
    headingRef.current?.focus({ preventScroll: true });
    if (lastMovement() !== "back-forward") headingRef.current?.scrollIntoView({ block: "start" });
  }, [activeNumber]);

  const title = data
    ? data.book_title + (activeChapter ? `, chapter ${activeNumber}: ${activeChapter.title}` : "")
    : unavailableReason
      ? "Book unavailable"
      : null;
  useEffect(() => {
    if (title) onTitle(title);
  }, [title, onTitle]);

  /** Choosing a chapter saves it as the reader's place; following a bookmark only looks. */
  const chapterState = (idx: number, save: boolean) => ({
    from: entryState().from,
    saveChapter: save && idx !== activeChapterIdx
  });

  function showChapter(idx: number, save: boolean) {
    navigate(paths.reader(editionId, chapters[idx].chapter_number), { state: chapterState(idx, save) });
  }

  async function handleInBookSearch(e: FormEvent) {
    e.preventDefault();
    if (!bookQuery.trim()) return;
    setSearchLoading(true);
    setActionError(null);
    try {
      const res = await api.searchInEdition(token, editionId, bookQuery.trim());
      setSearchHits(res.hits);
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Search failed.");
    } finally {
      setSearchLoading(false);
    }
  }

  async function handleAddBookmark(e: FormEvent) {
    e.preventDefault();
    if (!data) return;
    setActionError(null);
    try {
      const created = await api.createBookmark(token, {
        edition_id: editionId,
        location: currentLocation,
        label: bookmarkLabel.trim() || activeChapter?.title
      });
      setBookmarkLabel("");
      setData({ ...data, bookmarks: [created, ...data.bookmarks] });
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Could not add bookmark.");
    }
  }

  async function handleDeleteBookmark(id: string) {
    if (!data) return;
    await api.deleteBookmark(token, id);
    setData({ ...data, bookmarks: data.bookmarks.filter((b) => b.id !== id) });
  }

  function handleCaptureSelection() {
    const selected = window.getSelection()?.toString().trim();
    if (selected) setHighlightText(selected);
  }

  async function handleAddHighlight(e: FormEvent) {
    e.preventDefault();
    if (!data || !highlightText.trim()) return;
    setActionError(null);
    try {
      const created = await api.createHighlight(token, {
        edition_id: editionId,
        location: currentLocation,
        selected_text: highlightText.trim(),
        color: highlightColor
      });
      setHighlightText("");
      setData({ ...data, highlights: [created, ...data.highlights] });
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Could not save highlight.");
    }
  }

  async function handleDeleteHighlight(id: string) {
    if (!data) return;
    await api.deleteHighlight(token, id);
    setData({ ...data, highlights: data.highlights.filter((h) => h.id !== id) });
  }

  async function handleAddNote(e: FormEvent) {
    e.preventDefault();
    if (!data || !noteContent.trim()) return;
    setActionError(null);
    try {
      const created = await api.createNote(token, {
        edition_id: editionId,
        location: currentLocation,
        content: noteContent.trim()
      });
      setNoteContent("");
      setData({ ...data, notes: [created, ...data.notes] });
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Could not save note.");
    }
  }

  async function handleDeleteNote(id: string) {
    if (!data) return;
    await api.deleteNote(token, id);
    setData({ ...data, notes: data.notes.filter((n) => n.id !== id) });
  }

  if (loading) {
    return <p role="status" className="text-sm text-slate-400">Loading authorized reader...</p>;
  }

  if (unavailableReason || !data) {
    return (
      <div role="alert" className="rounded-lg border border-amber-800 bg-amber-950/40 p-6">
        <h1 className="text-lg font-semibold text-amber-200">Book Unavailable in Reader</h1>
        <p className="mt-2 text-sm text-amber-100/90">
          {unavailableReason ?? "Access could not be verified."}
        </p>
        <Link href={back.href} className="mt-4 inline-block rounded bg-slate-800 px-4 py-2 text-sm hover:bg-slate-700">
          {back.label}
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-4">
        <div>
          <Link href={back.href} className="mb-1 inline-block text-xs text-indigo-400 hover:underline">
            ← {back.label}
          </Link>
          <h1 className="text-xl font-bold">{data.book_title}</h1>
          <p className="text-xs text-slate-400">
            {data.edition_label ?? "Edition"} ({data.format_type.toUpperCase()})
            {data.reading_progress
              ? ` • Progress: ${data.reading_progress.progress}% (${data.reading_progress.location})`
              : " • Progress: 0%"}
          </p>
        </div>
        {data.attribution_text && (
          <div className="rounded border border-slate-800 bg-slate-900 px-3 py-1.5 text-xs text-slate-300">
            {data.attribution_text}
          </div>
        )}
      </div>

      <Notices status={actionStatus} error={actionError} className="mt-4 px-3 py-2 text-xs" />

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Chapters & In-book Search */}
        <aside aria-label="Chapters and search" className="space-y-4 lg:col-span-3">
          <form onSubmit={handleInBookSearch} className="space-y-2 rounded-lg border border-slate-800 bg-slate-900 p-3">
            <label htmlFor="book-search" className="block text-xs font-semibold text-slate-300">
              Search Within Book
            </label>
            <div className="flex gap-1.5">
              <input
                id="book-search"
                value={bookQuery}
                onChange={(e) => setBookQuery(e.target.value)}
                placeholder="Keyword..."
                className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs"
              />
              <button type="submit" className="rounded bg-indigo-600 px-2.5 py-1.5 text-xs text-white">
                {searchLoading ? "..." : "Find"}
              </button>
            </div>
            {searchHits !== null && (
              <div className="space-y-1.5 pt-2 text-xs">
                <div className="flex items-center justify-between text-slate-400">
                  <span role="status">{searchHits.length} chapter match(es)</span>
                  <button type="button" onClick={() => setSearchHits(null)} className="text-indigo-400">
                    Clear
                  </button>
                </div>
                {searchHits.map((hit) => (
                  <button
                    key={hit.chapter_id}
                    type="button"
                    onClick={() => {
                      const idx = data.chapters.findIndex((c) => c.id === hit.chapter_id);
                      if (idx >= 0) showChapter(idx, true);
                    }}
                    className="block w-full rounded border border-slate-800 bg-slate-950 p-2 text-left hover:border-indigo-700"
                  >
                    <div className="font-medium text-indigo-300">
                      Ch. {hit.chapter_number}: {hit.chapter_title}
                    </div>
                    <div className="mt-0.5 text-slate-400">{hit.snippet}</div>
                  </button>
                ))}
              </div>
            )}
          </form>

          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
              Chapters ({data.chapters.length})
            </h2>
            {data.chapters.length === 0 ? (
              <p className="text-xs text-slate-400">No chapters attached to this edition yet.</p>
            ) : (
              <ul className="space-y-1">
                {data.chapters.map((ch, idx) => (
                  <li key={ch.id}>
                    <Link
                      href={paths.reader(editionId, ch.chapter_number)}
                      state={chapterState(idx, true)}
                      aria-current={idx === activeChapterIdx ? "true" : undefined}
                      className={`block rounded px-2.5 py-2 text-xs ${
                        idx === activeChapterIdx
                          ? "bg-indigo-600 text-white"
                          : "text-slate-300 hover:bg-slate-800"
                      }`}
                    >
                      {ch.chapter_number}. {ch.title}
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </aside>

        {/* Center: Reading Canvas */}
        <article className="rounded-lg border border-slate-800 bg-slate-900/70 p-6 lg:col-span-6">
          {activeChapter ? (
            <>
              <div className="mb-4 flex items-center justify-between border-b border-slate-800 pb-3">
                <div>
                  <span className="text-xs text-indigo-400">Chapter {activeChapter.chapter_number}</span>
                  <h2 ref={headingRef} tabIndex={-1} data-landing className="scroll-mt-16 text-xl font-bold">
                    {activeChapter.title}
                  </h2>
                </div>
                <button
                  type="button"
                  onClick={handleCaptureSelection}
                  className="rounded border border-slate-700 px-2.5 py-1 text-xs text-slate-300 hover:bg-slate-800"
                >
                  Use Selected Text for Highlight
                </button>
              </div>
              <div className="whitespace-pre-wrap text-base leading-relaxed text-slate-200">
                {activeChapter.content_text}
              </div>
              <div className="mt-8 flex items-center justify-between border-t border-slate-800 pt-4 text-xs">
                <button
                  type="button"
                  disabled={activeChapterIdx === 0}
                  onClick={() => showChapter(activeChapterIdx - 1, true)}
                  className="rounded bg-slate-800 px-3 py-1.5 disabled:opacity-40"
                >
                  Previous Chapter
                </button>
                <button
                  type="button"
                  onClick={() => void handleSaveProgress(activeChapterIdx)}
                  className="rounded bg-indigo-600 px-3 py-1.5 text-white"
                >
                  Save Reading Position
                </button>
                <button
                  type="button"
                  disabled={activeChapterIdx >= data.chapters.length - 1}
                  onClick={() => showChapter(activeChapterIdx + 1, true)}
                  className="rounded bg-slate-800 px-3 py-1.5 disabled:opacity-40"
                >
                  Next Chapter
                </button>
              </div>
            </>
          ) : (
            <p className="text-sm text-slate-400">
              This edition is rights-verified for display, but no chapters have been ingested yet.
            </p>
          )}
        </article>

        {/* Right: Private Bookmarks, Highlights & Notes */}
        <aside aria-label="Bookmarks, highlights and notes" className="space-y-4 lg:col-span-3">
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-400">Bookmarks</h2>
            <form onSubmit={handleAddBookmark} className="mt-2 flex gap-1.5">
              <input
                aria-label="Bookmark label"
                value={bookmarkLabel}
                onChange={(e) => setBookmarkLabel(e.target.value)}
                placeholder={`Label (${currentLocation})`}
                className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs"
              />
              <button type="submit" className="rounded bg-slate-800 px-2.5 py-1 text-xs hover:bg-slate-700">
                Save
              </button>
            </form>
            <ul className="mt-2 space-y-1.5 text-xs">
              {data.bookmarks.map((bm) => (
                <li key={bm.id} className="flex items-center justify-between rounded bg-slate-950 px-2.5 py-1.5">
                  <button
                    type="button"
                    onClick={() => {
                      const chNum = Number(bm.location.split(":")[1]);
                      const idx = data.chapters.findIndex((c) => c.chapter_number === chNum);
                      if (idx >= 0) showChapter(idx, false);
                    }}
                    className="text-left text-indigo-300 hover:underline"
                  >
                    {bm.label ?? bm.location} ({bm.location})
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleDeleteBookmark(bm.id)}
                      aria-label={`Delete bookmark ${bm.label ?? bm.location}`}
                    className="text-slate-400 hover:text-rose-400"
                  >
                    ×
                  </button>
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-400">Highlights</h2>
            <form onSubmit={handleAddHighlight} className="mt-2 space-y-2">
              <textarea
                aria-label="Passage to highlight"
                rows={2}
                value={highlightText}
                onChange={(e) => setHighlightText(e.target.value)}
                placeholder="Paste or select passage text..."
                className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs"
              />
              <div className="flex items-center justify-between gap-2">
                <select
                  aria-label="Highlight colour"
                  value={highlightColor}
                  onChange={(e) =>
                    setHighlightColor(e.target.value as "amber" | "emerald" | "sky" | "rose")
                  }
                  className="rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs"
                >
                  <option value="amber">Amber</option>
                  <option value="emerald">Emerald</option>
                  <option value="sky">Sky</option>
                  <option value="rose">Rose</option>
                </select>
                <button type="submit" className="rounded bg-slate-800 px-2.5 py-1 text-xs hover:bg-slate-700">
                  Highlight
                </button>
              </div>
            </form>
            <ul className="mt-2 space-y-1.5 text-xs">
              {data.highlights.map((hl) => (
                <li
                  key={hl.id}
                  className={`rounded border p-2 ${HIGHLIGHT_STYLES[hl.color] ?? HIGHLIGHT_STYLES.amber}`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <span>“{hl.selected_text}”</span>
                    <button
                      type="button"
                      onClick={() => void handleDeleteHighlight(hl.id)}
                      aria-label={`Delete highlight: ${hl.selected_text.slice(0, 60)}`}
                      className="text-slate-400 hover:text-rose-300"
                    >
                      ×
                    </button>
                  </div>
                  <div className="mt-1 text-[11px] opacity-75">{hl.location}</div>
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <div className="flex items-center justify-between">
              <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-400">Private Notes</h2>
              <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300">Private</span>
            </div>
            <form onSubmit={handleAddNote} className="mt-2 space-y-2">
              <textarea
                aria-label="Private note"
                rows={3}
                value={noteContent}
                onChange={(e) => setNoteContent(e.target.value)}
                placeholder={`Write a private note for ${currentLocation}...`}
                className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs"
              />
              <button type="submit" className="w-full rounded bg-indigo-600 py-1.5 text-xs text-white">
                Save Private Note
              </button>
            </form>
            <ul className="mt-2 space-y-1.5 text-xs">
              {data.notes.map((n) => (
                <li key={n.id} className="rounded border border-slate-800 bg-slate-950 p-2">
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-slate-200">{n.content}</p>
                    <button
                      type="button"
                      onClick={() => void handleDeleteNote(n.id)}
                      aria-label={`Delete note: ${n.content.slice(0, 60)}`}
                      className="text-slate-400 hover:text-rose-400"
                    >
                      ×
                    </button>
                  </div>
                  <div className="mt-1 text-[11px] text-slate-400">{n.location}</div>
                </li>
              ))}
            </ul>
          </div>
        </aside>
      </div>
    </div>
  );
}
