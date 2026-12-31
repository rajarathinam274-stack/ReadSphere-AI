import { type MutableRefObject, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { api, ApiError } from "../api";
import { HIGHLIGHT_STYLES } from "../reader/colours";
import { placeName } from "../reader/passages";
import { ANNOTATION_KINDS, type AnnotationKind, Link, navigate, paths } from "../router";
import type { AnnotatedBook, Annotations, ReadingNote } from "../types";
import { type Entry, KIND_NAMES, byBook, matching, without, wordsOf } from "./entries";
import { type Drafts, NoteEditor, editButtonId, useNoteDrafts } from "./NoteEditor";

/** What the page was showing when it was left. */
export interface KeptAnnotations {
  data: Annotations;
  drafts: Drafts;
  address: string;
}

interface MyAnnotationsProps {
  token: string;
  show: AnnotationKind | null;
  /** The search in the address. */
  addressQuery: string;
  kept: MutableRefObject<KeptAnnotations | null>;
}

const FILTERS: [AnnotationKind | null, string][] = [
  [null, "All"],
  ["highlights", "Highlights"],
  ["notes", "Notes"],
  ["bookmarks", "Bookmarks"]
];

const remove = { highlights: api.deleteHighlight, notes: api.deleteNote, bookmarks: api.deleteBookmark };

const day = (iso: string) => new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
// A new note's two times are set a moment apart.
const wasEdited = (note: ReadingNote) => Date.parse(note.updated_at) - Date.parse(note.created_at) > 1000;

const entryId = (entry: Entry) => `entry-${entry.item.id}`;
const deleteButtonId = (entry: Entry) => `delete-${entry.item.id}`;
const focusOn = (id: string) => document.getElementById(id)?.focus();

const actionClass = "flex min-h-11 items-center rounded px-3 hover:bg-slate-800";

export function MyAnnotations({ token, show, addressQuery, kept }: MyAnnotationsProps) {
  const [data, setData] = useState<Annotations | null>(kept.current?.data ?? null);
  const [problem, setProblem] = useState<string | null>(null);
  const [query, setQuery] = useState(addressQuery);
  const { drafts, startDraft, changeDraft, endDraft } = useNoteDrafts(kept.current?.drafts);
  /** A note just edited stays in view until the list is asked for something else, even if it no longer matches. */
  const [justSaved, setJustSaved] = useState<string | null>(null);
  const [asking, setAsking] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteProblem, setDeleteProblem] = useState<string | null>(null);
  const [said, setSaid] = useState("");
  const headingRef = useRef<HTMLHeadingElement>(null);
  const changes = useRef(0);

  const load = useCallback(async () => {
    setProblem(null);
    const before = changes.current;
    try {
      const fresh = await api.listAnnotations(token);
      // An answer from before a change would bring back what was changed.
      if (before === changes.current) setData(fresh);
    } catch (err) {
      setProblem(err instanceof ApiError ? err.message : "Your annotations could not be fetched. Check your connection.");
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  // The search is part of the address. Typing updates it once the typing pauses; Back and links set it.
  useEffect(() => {
    setQuery((typed) => (typed.trim() === addressQuery ? typed : addressQuery));
  }, [addressQuery]);
  useEffect(() => {
    if (query.trim() === addressQuery) return;
    const timer = setTimeout(() => navigate(paths.annotations(show, query), { replace: true }), 400);
    return () => clearTimeout(timer);
  }, [query, addressQuery, show]);

  useEffect(() => {
    if (data) kept.current = { data, drafts, address: paths.annotations(show, query) };
  }, [data, drafts, show, query, kept]);

  const groups = useMemo(() => (data ? byBook(data) : []), [data]);
  const found = useMemo(() => matching(groups, query), [groups, query]);
  const count = (kind: AnnotationKind | null) =>
    found.reduce((sum, { entries }) => sum + (kind ? entries.filter((e) => e.kind === kind).length : entries.length), 0);

  const shown = useMemo(() => {
    const wanted = new Set(found.flatMap(({ entries }) => entries.filter((e) => !show || e.kind === show)));
    return groups
      .map(({ book, entries }) => ({
        book,
        entries: entries.filter((e) => wanted.has(e) || drafts[e.item.id] !== undefined || e.item.id === justSaved)
      }))
      .filter(({ entries }) => entries.length);
  }, [groups, found, show, drafts, justSaved]);

  const total = count(show);

  function choose(kind: AnnotationKind | null) {
    setJustSaved(null);
    navigate(paths.annotations(kind, query), { replace: true });
  }

  function search(text: string) {
    setJustSaved(null);
    setQuery(text);
  }

  async function saveNote(id: string, content: string) {
    const saved = await api.updateNote(token, id, { content });
    changes.current++;
    setJustSaved(id);
    setSaid("Note saved.");
    setData((now) => now && { ...now, notes: now.notes.map((n) => (n.id === id ? saved : n)) });
  }

  function askToDelete(entry: Entry) {
    flushSync(() => {
      setAsking(entry.item.id);
      setDeleteProblem(null);
      setSaid("");
    });
    focusOn(`keep-${entry.item.id}`);
  }

  function keep(entry: Entry) {
    if (deleting) return;
    flushSync(() => setAsking(null));
    focusOn(deleteButtonId(entry));
  }

  async function confirmDelete(entry: Entry) {
    if (deleting) return;
    setDeleting(true);
    setDeleteProblem(null);
    try {
      await remove[entry.kind](token, entry.item.id);
    } catch (err) {
      // Already deleted in another tab is as good as deleted here.
      if (!(err instanceof ApiError && err.status === 404)) {
        setDeleteProblem(err instanceof ApiError ? err.message : "It was not deleted. Check your connection and try again.");
        setDeleting(false);
        return;
      }
    }
    changes.current++;
    const list = shown.flatMap(({ entries }) => entries);
    const at = list.findIndex((e) => e.item.id === entry.item.id);
    const next = list[at + 1] ?? list[at - 1];
    const heldFocus = document.getElementById(entryId(entry))?.contains(document.activeElement);
    flushSync(() => {
      setData((now) => now && without(now, entry));
      setAsking(null);
      setDeleting(false);
      setSaid(`${KIND_NAMES[entry.kind]} deleted.`);
    });
    if (!heldFocus) return;
    if (next) focusOn(entryId(next));
    else headingRef.current?.focus();
  }

  const actions = (entry: Entry, book: AnnotatedBook) => {
    const words = wordsOf(entry).slice(0, 60) || placeName(entry.item.location);
    const name = `${KIND_NAMES[entry.kind].toLowerCase()}: ${words}`;
    const chapter = Number(entry.item.location.split(":")[1]) || null;

    if (asking === entry.item.id) {
      return (
        <div role="group" aria-label={`Delete ${name}`} className="mt-2">
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <span className="mr-1 text-slate-200 max-sm:w-full">Delete this {KIND_NAMES[entry.kind].toLowerCase()} for good?</span>
            <button
              type="button"
              aria-disabled={deleting}
              onClick={() => void confirmDelete(entry)}
              className="min-h-11 rounded bg-rose-700 px-4 text-white hover:bg-rose-600"
            >
              {deleting ? "Deleting…" : "Delete"}
            </button>
            <button
              id={`keep-${entry.item.id}`}
              type="button"
              onClick={() => keep(entry)}
              className="min-h-11 rounded bg-slate-800 px-4 hover:bg-slate-700"
            >
              Keep
            </button>
          </div>
          <div role="alert">{deleteProblem && <p className="mt-2 text-sm text-rose-300">{deleteProblem}</p>}</div>
        </div>
      );
    }
    return (
      <div className="mt-1 flex flex-wrap items-center justify-between gap-x-4 text-sm">
        <p className="text-slate-400">
          {KIND_NAMES[entry.kind]}, {day(entry.item.created_at)}
          {entry.kind === "notes" && wasEdited(entry.item) && `, edited ${day(entry.item.updated_at)}`}
        </p>
        <div className="-mx-3 flex">
          {!book.unavailable_reason && (
            <Link
              href={paths.reader(book.edition_id, chapter)}
              state={{ from: "annotations", highlight: entry.kind === "highlights" ? entry.item.id : undefined }}
              aria-label={`Open in book, ${name}`}
              className={`${actionClass} text-indigo-300`}
            >
              Open in book
            </Link>
          )}
          {entry.kind === "notes" && (
            <button
              id={editButtonId(entry.item.id)}
              type="button"
              onClick={() => {
                setSaid("");
                startDraft(entry.item);
              }}
              aria-label={`Edit ${name}`}
              className={`${actionClass} text-indigo-300`}
            >
              Edit
            </button>
          )}
          <button
            id={deleteButtonId(entry)}
            type="button"
            onClick={() => askToDelete(entry)}
            aria-label={`Delete ${name}`}
            className={`${actionClass} text-slate-300`}
          >
            Delete
          </button>
        </div>
      </div>
    );
  };

  const words = (entry: Entry) => {
    if (entry.kind === "highlights") {
      return (
        <blockquote
          className={`whitespace-pre-line break-words rounded border px-3 py-2 leading-relaxed ${HIGHLIGHT_STYLES[entry.item.color] ?? HIGHLIGHT_STYLES.amber}`}
        >
          {entry.item.selected_text}
        </blockquote>
      );
    }
    return (
      <p className="whitespace-pre-line break-words leading-relaxed text-slate-100">
        {wordsOf(entry) || placeName(entry.item.location)}
      </p>
    );
  };

  return (
    <section aria-labelledby="annotations-heading" className="mx-auto max-w-3xl">
      <h1 id="annotations-heading" ref={headingRef} tabIndex={-1} className="text-2xl font-bold">
        My Annotations
      </h1>
      <p className="mt-1 text-sm text-slate-400">Your highlights, notes and bookmarks from every book.</p>

      <p role="status" className="sr-only">
        {said}
      </p>

      {problem && (
        <div role="alert" className="mt-6 rounded border border-rose-800 bg-rose-950/50 p-4 text-sm text-rose-200">
          <p>{problem}</p>
          {data && <p className="mt-1">This is the list as it was when you last opened it.</p>}
          <button
            type="button"
            onClick={() => void load()}
            className="mt-3 min-h-11 rounded bg-rose-800 px-4 text-white hover:bg-rose-700"
          >
            Try again
          </button>
        </div>
      )}
      {!data && !problem && (
        <p role="status" className="mt-6 text-sm text-slate-400">
          Loading your annotations...
        </p>
      )}

      {data && groups.length === 0 && (
        <div className="mt-6 rounded border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-300">
          <p>You have no annotations yet. Select a passage while you read to highlight it, or write a note beside the text.</p>
          <Link
            href={paths.library()}
            className="mt-4 inline-flex min-h-11 items-center rounded bg-indigo-600 px-4 font-medium text-white hover:bg-indigo-500"
          >
            Go to My Library
          </Link>
        </div>
      )}

      {groups.length > 0 && (
        <>
          <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
            <div role="group" aria-label="Show" className="flex flex-wrap gap-1 text-sm">
              {FILTERS.map(([kind, label]) => (
                <button
                  key={label}
                  type="button"
                  aria-pressed={show === kind}
                  onClick={() => choose(kind)}
                  className={`min-h-11 rounded px-3 ${show === kind ? "bg-slate-700 text-white" : "text-slate-300 hover:bg-slate-800"}`}
                >
                  {label} <span className="tabular-nums">{count(kind)}</span>
                </button>
              ))}
            </div>
            <input
              type="search"
              value={query}
              onChange={(e) => search(e.target.value)}
              placeholder="Search words or books"
              aria-label="Search my annotations"
              className="min-h-11 w-full rounded border border-slate-700 bg-slate-900 px-3 text-sm placeholder-slate-400 sm:w-56"
            />
          </div>
          <p role="status" className="sr-only">
            {query.trim() || show ? `${total} found` : ""}
          </p>

          {total === 0 && (
            <div className="mt-8 text-sm text-slate-300">
              <p className="break-words">
                {query.trim()
                  ? `No ${show ?? "annotations"} match “${query.trim()}”.`
                  : `You have no ${show} yet.`}
              </p>
              <button
                type="button"
                onClick={() => {
                  setJustSaved(null);
                  setQuery("");
                  navigate(paths.annotations(), { replace: true });
                  headingRef.current?.focus();
                }}
                className="mt-3 min-h-11 rounded bg-slate-800 px-4 hover:bg-slate-700"
              >
                Show all annotations
              </button>
            </div>
          )}

          {shown.map(({ book, entries }) => (
            <section key={book.edition_id} aria-label={book.title} className="mt-10">
              <h2 className="break-words text-xl font-semibold">
                {book.unavailable_reason ? (
                  book.title
                ) : (
                  <Link href={paths.book(book.book_id)} className="hover:underline">
                    {book.title}
                  </Link>
                )}
              </h2>
              <p className="mt-0.5 text-sm text-slate-400">
                {[book.authors.join(", "), book.edition_label].filter(Boolean).join(", ")}
              </p>
              {book.unavailable_reason && (
                <p className="mt-2 text-sm text-amber-200">
                  This book cannot be opened at the moment. Your annotations are still yours to edit or delete.
                </p>
              )}
              {[...new Set(entries.map((e) => placeName(e.item.location)))].map((place) => (
                <div key={place} className="mt-5">
                  <h3 className="border-b border-slate-800 pb-2 text-sm font-medium text-slate-300">{place}</h3>
                  <ul className="divide-y divide-slate-800/70">
                    {entries
                      .filter((e) => placeName(e.item.location) === place)
                      .map((entry) => (
                        <li key={entry.item.id} id={entryId(entry)} tabIndex={-1} className="pb-2 pt-4">
                          {entry.kind === "notes" && drafts[entry.item.id] !== undefined ? (
                            <NoteEditor
                              note={entry.item}
                              draft={drafts[entry.item.id]}
                              onChange={(text) => changeDraft(entry.item.id, text)}
                              onSave={(text) => saveNote(entry.item.id, text)}
                              onClose={() => endDraft(entry.item.id)}
                            />
                          ) : (
                            <>
                              {words(entry)}
                              {actions(entry, book)}
                            </>
                          )}
                        </li>
                      ))}
                  </ul>
                </div>
              ))}
            </section>
          ))}
        </>
      )}
    </section>
  );
}
