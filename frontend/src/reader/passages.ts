import type { Chapter, Highlight } from "../types";

/** A stretch of a chapter's text, counted in characters from its start. */
export interface Passage {
  start: number;
  end: number;
}

export interface Word extends Passage {
  paragraph: number;
}

export const samePassage = (a: Passage | null, b: Passage | null) => a?.start === b?.start && a?.end === b?.end;

// ---- places --------------------------------------------------------------------------------
// A place is stored as "chapter:2". A highlight adds where its passage starts: "chapter:2:145".

export const chapterIn = (location: string) => Number(location.split(":")[1]);

export function placeName(location: string): string {
  const chapter = chapterIn(location);
  return location.startsWith("chapter:") && chapter ? `Chapter ${chapter}` : location;
}

// ---- text ----------------------------------------------------------------------------------

/** Imported chapters often begin with their own title, which is already shown as a heading. */
export function bodyStart({ title, content_text }: Pick<Chapter, "title" | "content_text">): number {
  const found = /^\s*([^\n]+)\n\s*/.exec(content_text);
  const repeats = found?.[1].trim().toLowerCase() === title.trim().toLowerCase();
  return found && repeats && found[0].length < content_text.length ? found[0].length : 0;
}

export function splitParagraphs(text: string, from: number): Passage[] {
  const paragraphs: Passage[] = [];
  const add = (start: number, stop: number) => {
    const end = start + text.slice(start, stop).trimEnd().length;
    if (end > start) paragraphs.push({ start, end });
  };
  let start = from;
  for (const gap of text.slice(from).matchAll(/\n(?:[^\S\n]*\n)+/g)) {
    add(start, from + gap.index);
    start = from + gap.index + gap[0].length;
  }
  add(start, text.length);
  return paragraphs;
}

/** Words as the language divides them, each with the punctuation that follows it. */
export function splitWords(text: string, paragraphs: Passage[]): Word[] {
  const segmenter = typeof Intl.Segmenter === "function" ? new Intl.Segmenter(undefined, { granularity: "word" }) : null;
  const words: Word[] = [];
  paragraphs.forEach(({ start, end }, paragraph) => {
    const line = text.slice(start, end);
    if (!segmenter) {
      for (const m of line.matchAll(/\S+/g)) {
        words.push({ start: start + m.index, end: start + m.index + m[0].length, paragraph });
      }
      return;
    }
    let joins = false;
    for (const { segment, index, isWordLike } of segmenter.segment(line)) {
      if (isWordLike) words.push({ start: start + index, end: start + index + segment.length, paragraph });
      else if (joins && !/^\s/.test(segment)) words[words.length - 1].end = start + index + segment.length;
      joins = Boolean(isWordLike) || (joins && !/^\s/.test(segment));
    }
  });
  return words;
}

const plain = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/**
 * Find a highlight in its chapter. Older highlights have no starting point, and a chapter can be imported
 * again with small changes, so when the words are not where they were the nearest match is used.
 */
export function locate(text: string, { location, selected_text }: Highlight): Passage | null {
  const start = Number(location.split(":")[2] ?? NaN);
  if (text.startsWith(selected_text, start || 0) && !Number.isNaN(start)) {
    return { start, end: start + selected_text.length };
  }
  const words = selected_text.trim().split(/\s+/).map(plain);
  let best: Passage | null = null;
  for (const m of text.matchAll(new RegExp(words.join("\\s+"), "g"))) {
    const here = { start: m.index, end: m.index + m[0].length };
    if (!best || Math.abs(here.start - start) < Math.abs(best.start - start)) best = here;
  }
  return best;
}

// ---- the page ------------------------------------------------------------------------------
// Each paragraph element carries its starting character in data-at and holds exactly that text.

const paragraphsOf = (body: HTMLElement) => body.querySelectorAll<HTMLElement>("[data-at]");
const startOf = (paragraph: HTMLElement) => Number(paragraph.dataset.at);

/** Index of the last item that passes, where every item before it passes too; -1 when none does. */
export function lastWhere(length: number, passes: (index: number) => boolean): number {
  let lo = 0;
  let hi = length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (passes(mid)) lo = mid + 1;
    else hi = mid;
  }
  return lo - 1;
}

function characterAt(body: HTMLElement, node: Node, offset: number): number {
  const paragraphs = paragraphsOf(body);
  const range = document.createRange();
  const side = (i: number) => {
    range.selectNodeContents(paragraphs[i]);
    return range.comparePoint(node, offset);
  };
  const i = lastWhere(paragraphs.length, (n) => side(n) >= 0);
  if (i < 0) return startOf(paragraphs[0]);
  if (side(i) === 0) range.setEnd(node, offset);
  return startOf(paragraphs[i]) + range.toString().length;
}

/** What the reader has selected in the chapter, without the spaces around it. */
export function selectedPassage(body: HTMLElement, text: string): Passage | null {
  const selection = window.getSelection();
  if (!selection?.rangeCount || selection.isCollapsed) return null;
  const range = selection.getRangeAt(0);
  if (!range.intersectsNode(body) || !paragraphsOf(body).length) return null;
  const start = characterAt(body, range.startContainer, range.startOffset);
  const words = text.slice(start, characterAt(body, range.endContainer, range.endOffset));
  if (!words.trim()) return null;
  const from = start + words.length - words.trimStart().length;
  return { start: from, end: from + words.trim().length };
}

export function rangeOf(body: HTMLElement, { start, end }: Passage): Range | null {
  const paragraphs = paragraphsOf(body);
  const place = (at: number, closing: boolean): [Node, number] | null => {
    const i = lastWhere(paragraphs.length, (n) => (closing ? startOf(paragraphs[n]) < at : startOf(paragraphs[n]) <= at));
    if (i < 0) return null;
    const texts = document.createTreeWalker(paragraphs[i], NodeFilter.SHOW_TEXT);
    let left = at - startOf(paragraphs[i]);
    let node = texts.nextNode() as Text | null;
    for (let next = texts.nextNode() as Text | null; node && next && left >= node.length + (closing ? 1 : 0); ) {
      left -= node.length;
      node = next;
      next = texts.nextNode() as Text | null;
    }
    return node && [node, Math.min(left, node.length)];
  };
  const from = place(start, false);
  const to = place(end, true);
  if (!from || !to) return null;
  const range = document.createRange();
  range.setStart(...from);
  range.setEnd(...to);
  return range;
}
