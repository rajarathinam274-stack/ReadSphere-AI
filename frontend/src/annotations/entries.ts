import type { AnnotationKind } from "../router";
import { chapterIn } from "../reader/passages";
import type { AnnotatedBook, Annotations, Bookmark, Highlight, ReadingNote } from "../types";

export type Entry =
  | { kind: "highlights"; item: Highlight }
  | { kind: "notes"; item: ReadingNote }
  | { kind: "bookmarks"; item: Bookmark };

export interface BookEntries {
  book: AnnotatedBook;
  entries: Entry[];
}

export const KIND_NAMES: Record<AnnotationKind, string> = { highlights: "Highlight", notes: "Note", bookmarks: "Bookmark" };

export function wordsOf({ kind, item }: Entry): string {
  if (kind === "highlights") return item.selected_text;
  return kind === "notes" ? item.content : (item.label ?? "");
}

const lastTouched = (entry: Entry) => (entry.kind === "notes" ? entry.item.updated_at : entry.item.created_at);

/** Where an entry falls in its book. Notes and bookmarks belong to a whole chapter, so they come before its passages. */
function inReadingOrder(a: Entry, b: Entry): number {
  const place = ({ item }: Entry) => [chapterIn(item.location) || Infinity, Number(item.location.split(":")[2] ?? -1)];
  const [chapterA, startA] = place(a);
  const [chapterB, startB] = place(b);
  if (chapterA !== chapterB) return chapterA < chapterB ? -1 : 1;
  return startA - startB || a.item.created_at.localeCompare(b.item.created_at);
}

/** Entries by book, in reading order. The book annotated most recently comes first. */
export function byBook({ books, highlights, notes, bookmarks }: Annotations): BookEntries[] {
  const groups = new Map(books.map((book) => [book.edition_id, { book, entries: [] as Entry[], latest: "" }]));
  const all: Entry[] = [
    ...bookmarks.map((item) => ({ kind: "bookmarks" as const, item })),
    ...notes.map((item) => ({ kind: "notes" as const, item })),
    ...highlights.map((item) => ({ kind: "highlights" as const, item }))
  ];
  for (const entry of all) {
    const group = groups.get(entry.item.edition_id);
    if (!group) continue;
    group.entries.push(entry);
    if (lastTouched(entry) > group.latest) group.latest = lastTouched(entry);
  }
  return [...groups.values()]
    .filter((group) => group.entries.length)
    .sort((a, b) => b.latest.localeCompare(a.latest))
    .map(({ book, entries }) => ({ book, entries: entries.sort(inReadingOrder) }));
}

/** Entries whose words, or whose book's title or author, contain what was typed. */
export function matching(groups: BookEntries[], query: string): BookEntries[] {
  const wanted = query.trim().toLocaleLowerCase();
  if (!wanted) return groups;
  const has = (text: string) => text.toLocaleLowerCase().includes(wanted);
  return groups.map(({ book, entries }) => ({
    book,
    entries: has(`${book.title} ${book.authors.join(" ")}`) ? entries : entries.filter((entry) => has(wordsOf(entry)))
  }));
}

export function without(data: Annotations, { kind, item }: Entry): Annotations {
  const drop = <T extends { id: string }>(list: T[]) => list.filter((other) => other.id !== item.id);
  return { ...data, [kind]: drop<Highlight | ReadingNote | Bookmark>(data[kind]) };
}
