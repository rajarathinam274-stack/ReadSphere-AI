import { FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError } from "./api";
import { NoteEditor, editButtonId, useNoteDrafts } from "./annotations/NoteEditor";
import { Notices } from "./Notices";
import { Link, entryState, lastMovement, navigate, paths } from "./router";
import { HIGHLIGHT_STYLES } from "./reader/colours";
import { type HighlightColour, ReadingText } from "./reader/ReadingText";
import { type Passage, chapterIn, placeName } from "./reader/passages";
import { TypeControls, useTypeSettings } from "./reader/typeSettings";
import type { Chapter, Highlight, InBookSearchHit, ReaderPayload } from "./types";

interface ReaderViewProps {
  token: string;
  editionId: string;
  /** Chapter number in the address, or null to open at the saved place. */
  chapter: number | null;
  back: { href: string; label: string };
  onTitle: (title: string) => void;
}

const KEYS = [
  ["← →", "Previous or next chapter"],
  ["Space", "Down a screen (with Shift, up)"],
  ["Shift + →", "Pick the first word on the screen, then one more word each time"],
  ["Arrows", "Move the picked word: ← → by word, ↑ ↓ by paragraph"],
  ["Shift + ↓", "Pick to the end of the paragraph"],
  ["Enter", "Highlight what you picked"],
  ["Tab", "Go to the highlight colours"],
  ["Esc", "Let go of it"]
];

export function ReaderView({ token, editionId, chapter, back, onTitle }: ReaderViewProps) {
  const [data, setData] = useState<ReaderPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [unavailableReason, setUnavailableReason] = useState<string | null>(null);

  const [bookQuery, setBookQuery] = useState("");
  const [searchHits, setSearchHits] = useState<InBookSearchHit[] | null>(null);
  const [searchLoading, setSearchLoading] = useState(false);

  const [bookmarkLabel, setBookmarkLabel] = useState("");
  const [noteContent, setNoteContent] = useState("");
  const { drafts, startDraft, changeDraft, endDraft } = useNoteDrafts();
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionStatus, setActionStatus] = useState<string | null>(null);
  const { settings, change, style } = useTypeSettings();
  /** A highlight chosen from the list, until the page has gone to it. */
  const [sought, setSought] = useState<Highlight | null>(null);
  const onArrive = useCallback(() => setSought(null), []);

  // Good news steps aside by itself. Problems stay until they are closed.
  useEffect(() => {
    if (!actionStatus) return;
    const timer = setTimeout(() => setActionStatus(null), 5000);
    return () => clearTimeout(timer);
  }, [actionStatus]);

  const loadReader = useCallback(async () => {
    setLoading(true);
    setUnavailableReason(null);
    try {
      const res = await api.openReader(token, editionId);
      setData(res);
      const wanted = res.highlights.find((h) => h.id === entryState().highlight);
      if (wanted && res.chapters.some((c) => c.chapter_number === chapterIn(wanted.location))) setSought(wanted);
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
  const indexOf = (number: number) => chapters.findIndex((c) => c.chapter_number === number);
  const addressIdx = chapter === null ? -1 : indexOf(chapter);
  const activeChapterIdx = addressIdx >= 0 ? addressIdx : Math.max(0, indexOf(chapterIn(data?.reading_progress?.location ?? "")));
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
    if (sought && chapterIn(sought.location) === activeNumber) return; // the text goes to the passage instead
    headingRef.current?.focus({ preventScroll: true });
    if (lastMovement() !== "back-forward") headingRef.current?.scrollIntoView({ block: "start" });
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only a change of chapter moves the page
  }, [activeNumber]);

  const allHighlights = data?.highlights;
  const chapterHighlights = useMemo(
    () => (allHighlights ?? []).filter((h) => chapterIn(h.location) === activeNumber),
    [allHighlights, activeNumber]
  );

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
    setActionError(null);
    try {
      await api.deleteBookmark(token, id);
      setData((now) => now && { ...now, bookmarks: now.bookmarks.filter((b) => b.id !== id) });
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Could not delete the bookmark.");
    }
  }

  async function handleHighlight(passage: Passage, color: HighlightColour, old?: Highlight) {
    if (!activeChapter) return;
    const created = await api.createHighlight(token, {
      edition_id: editionId,
      location: `${currentLocation}:${passage.start}`,
      selected_text: activeChapter.content_text.slice(passage.start, passage.end),
      color
    });
    setData((now) => now && { ...now, highlights: [created, ...now.highlights] });
    if (old) await handleDeleteHighlight(old.id);
  }

  async function handleDeleteHighlight(id: string) {
    await api.deleteHighlight(token, id);
    setData((now) => now && { ...now, highlights: now.highlights.filter((h) => h.id !== id) });
  }

  function goToHighlight(highlight: Highlight) {
    const idx = indexOf(chapterIn(highlight.location));
    if (idx < 0) {
      setActionError("The chapter this highlight was made in is no longer in the book.");
      return;
    }
    setSought(highlight);
    if (idx !== activeChapterIdx) showChapter(idx, false);
  }

  function step(by: 1 | -1) {
    if (chapters[activeChapterIdx + by]) showChapter(activeChapterIdx + by, true);
    else setActionStatus(by > 0 ? "This is the last chapter." : "This is the first chapter.");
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
    setActionError(null);
    try {
      await api.deleteNote(token, id);
      setData((now) => now && { ...now, notes: now.notes.filter((n) => n.id !== id) });
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Could not delete the note.");
    }
  }

  async function handleEditNote(id: string, content: string) {
    const saved = await api.updateNote(token, id, { content });
    setData((now) => now && { ...now, notes: now.notes.map((n) => (n.id === id ? saved : n)) });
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
              ? ` • Progress: ${data.reading_progress.progress}% (${placeName(data.reading_progress.location)})`
              : " • Progress: 0%"}
          </p>
        </div>
        {data.attribution_text && (
          <div className="rounded border border-slate-800 bg-slate-900 px-3 py-1.5 text-xs text-slate-300">
            {data.attribution_text}
          </div>
        )}
      </div>

      {/* Over the page rather than in it, so a message never pushes the text about. */}
      <div
        className={`fixed inset-x-4 bottom-4 z-20 mx-auto max-w-md ${actionStatus || actionError ? "rounded bg-slate-950 shadow-lg shadow-black/50" : ""}`}
      >
        <Notices
          status={actionStatus}
          error={actionError}
          onDismiss={() => setActionError(null)}
          className="px-4 py-2 text-sm"
        />
      </div>

      {/* The text comes first, so that phones and the Tab key reach it before the panels beside it. */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Center: Reading Canvas */}
        <article className="min-w-0 rounded-lg border border-slate-800 bg-slate-900/70 p-4 sm:p-6 lg:col-span-6 lg:col-start-4 lg:row-start-1">
          {activeChapter ? (
            <>
              <div className="mb-3 flex flex-wrap items-center justify-between gap-x-4">
                <TypeControls settings={settings} change={change} />
                <details className="relative text-sm text-slate-300 max-sm:hidden">
                  <summary className="flex min-h-11 cursor-pointer items-center rounded px-2 hover:bg-slate-800">Keyboard</summary>
                  <dl className="absolute right-0 z-10 grid w-96 grid-cols-[auto_1fr] gap-x-4 gap-y-2 rounded border border-slate-600 bg-slate-800 p-4 shadow-lg shadow-black/50">
                    {KEYS.map(([keys, what]) => (
                      <div key={keys} className="contents">
                        <dt className="font-medium text-slate-100">{keys}</dt>
                        <dd>{what}</dd>
                      </div>
                    ))}
                  </dl>
                </details>
              </div>
              <h2
                ref={headingRef}
                tabIndex={-1}
                data-landing
                className="mb-6 scroll-mt-4 text-balance border-t border-slate-800 pt-6 text-2xl font-bold"
              >
                {activeChapter.title}
              </h2>
              <ReadingText
                key={activeChapter.id}
                chapter={activeChapter}
                highlights={chapterHighlights}
                colour={data.highlights[0]?.color ?? "amber"}
                style={style}
                onHighlight={handleHighlight}
                onRemove={(highlight) => handleDeleteHighlight(highlight.id)}
                onStep={step}
                sought={sought && chapterIn(sought.location) === activeNumber ? sought : null}
                onArrive={onArrive}
              />
              <div className="mt-8 flex flex-wrap items-center justify-between gap-2 border-t border-slate-800 pt-4 text-sm">
                <button
                  type="button"
                  disabled={activeChapterIdx === 0}
                  onClick={() => step(-1)}
                  className="min-h-11 rounded bg-slate-800 px-3 hover:bg-slate-700 disabled:opacity-40"
                >
                  Previous Chapter
                </button>
                <button
                  type="button"
                  onClick={() => void handleSaveProgress(activeChapterIdx)}
                  className="min-h-11 rounded bg-indigo-600 px-3 text-white hover:bg-indigo-500"
                >
                  Save Reading Position
                </button>
                <button
                  type="button"
                  disabled={activeChapterIdx >= data.chapters.length - 1}
                  onClick={() => step(1)}
                  className="min-h-11 rounded bg-slate-800 px-3 hover:bg-slate-700 disabled:opacity-40"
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

        {/* Left: Chapters & In-book Search */}
        <aside aria-label="Chapters and search" className="space-y-4 lg:col-span-3 lg:col-start-1 lg:row-start-1">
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

        {/* Right: Private Bookmarks, Highlights & Notes */}
        <aside aria-label="Bookmarks, highlights and notes" className="space-y-4 lg:col-span-3 lg:col-start-10 lg:row-start-1">
          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-400">Bookmarks</h2>
            <form onSubmit={handleAddBookmark} className="mt-2 flex gap-1.5">
              <input
                aria-label="Bookmark label"
                value={bookmarkLabel}
                onChange={(e) => setBookmarkLabel(e.target.value)}
                placeholder={`Label (${placeName(currentLocation)})`}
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
                      const idx = indexOf(chapterIn(bm.location));
                      if (idx >= 0) showChapter(idx, false);
                    }}
                    className="text-left text-indigo-300 hover:underline"
                  >
                    {bm.label ?? placeName(bm.location)} ({placeName(bm.location)})
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleDeleteBookmark(bm.id)}
                    aria-label={`Delete bookmark ${bm.label ?? placeName(bm.location)}`}
                    className="-m-1.5 flex size-7 shrink-0 items-center justify-center text-slate-400 hover:text-rose-400"
                  >
                    ×
                  </button>
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-400">Highlights</h2>
            <p className="mt-2 text-xs text-slate-300">Select a passage in the text and choose a colour.</p>
            <ul className="mt-2 space-y-1.5 text-xs">
              {data.highlights.map((hl) => (
                <li
                  key={hl.id}
                  className={`rounded border p-2 ${HIGHLIGHT_STYLES[hl.color] ?? HIGHLIGHT_STYLES.amber}`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <button type="button" onClick={() => goToHighlight(hl)} className="min-w-0 break-words text-left hover:underline">
                      “{hl.selected_text}”
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        void handleDeleteHighlight(hl.id).catch((err) =>
                          setActionError(err instanceof ApiError ? err.message : "Could not remove the highlight.")
                        )
                      }
                      aria-label={`Delete highlight: ${hl.selected_text.slice(0, 60)}`}
                      className="-m-1.5 flex size-7 shrink-0 items-center justify-center text-slate-400 hover:text-rose-300"
                    >
                      ×
                    </button>
                  </div>
                  <div className="mt-1 text-[11px] opacity-75">{placeName(hl.location)}</div>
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
                placeholder={`Write a private note for ${placeName(currentLocation)}...`}
                className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs"
              />
              <button type="submit" className="w-full rounded bg-indigo-600 py-1.5 text-xs text-white">
                Save Private Note
              </button>
            </form>
            <ul className="mt-2 space-y-1.5 text-xs">
              {data.notes.map((n) => (
                <li key={n.id} className="rounded border border-slate-800 bg-slate-950 p-2">
                  {drafts[n.id] !== undefined ? (
                    <NoteEditor
                      note={n}
                      draft={drafts[n.id]}
                      onChange={(text) => changeDraft(n.id, text)}
                      onSave={(text) => handleEditNote(n.id, text)}
                      onClose={() => endDraft(n.id)}
                    />
                  ) : (
                    <>
                      <div className="flex items-start justify-between gap-2">
                        <p className="min-w-0 whitespace-pre-line break-words text-slate-200">{n.content}</p>
                        <button
                          type="button"
                          onClick={() => void handleDeleteNote(n.id)}
                          aria-label={`Delete note: ${n.content.slice(0, 60)}`}
                          className="-m-1.5 flex size-7 shrink-0 items-center justify-center text-slate-400 hover:text-rose-400"
                        >
                          ×
                        </button>
                      </div>
                      <div className="mt-1 flex items-center justify-between text-[11px] text-slate-400">
                        {placeName(n.location)}
                        <button
                          id={editButtonId(n.id)}
                          type="button"
                          onClick={() => startDraft(n)}
                          aria-label={`Edit note: ${n.content.slice(0, 60)}`}
                          className="-mx-2 px-2 py-1 text-xs text-indigo-300 hover:underline"
                        >
                          Edit
                        </button>
                      </div>
                    </>
                  )}
                </li>
              ))}
            </ul>
          </div>
          <Link href={paths.annotations()} className="inline-block py-2 text-sm text-indigo-300 hover:underline">
            Annotations from all my books
          </Link>
        </aside>
      </div>
    </div>
  );
}
