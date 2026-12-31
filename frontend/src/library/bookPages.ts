import type { Chapter } from "../types";

export interface PageBox {
  width: number;
  height: number;
}

export type BookPage =
  | { kind: "title" }
  | { kind: "contents"; first: number; count: number }
  | { kind: "text"; chapter: number; opens: boolean; text: string }
  | { kind: "message" };

const GAP = 40;
const INDENT = "\u2003";

/** Join hard-wrapped lines and mark paragraphs with an indent, as a printed book does. */
export function setAsProse(text: string): string {
  const clean = text.replace(/\r\n?/g, "\n").trim();
  const paragraphs = /\n\s*\n/.test(clean)
    ? clean.split(/\n\s*\n/).map((p) => p.replace(/\s*\n\s*/g, " ").trim())
    : clean.split("\n").map((p) => p.trim());
  return paragraphs.filter(Boolean).join(`\n${INDENT}`);
}

/** Imported chapters often begin with their own title, which the page already shows as a heading. */
function withoutHeading({ title, content_text }: Chapter): string {
  const [, first, rest] = /^\s*([^\n]+)\n([\s\S]*)$/.exec(content_text) ?? [];
  return first?.trim().toLowerCase() === title.trim().toLowerCase() && rest?.trim() ? rest : content_text;
}

/**
 * Split one chapter into pages. The browser lays the chapter out once in page-sized columns, then a
 * binary search finds the first word of each column. `host` must be in the document but out of sight.
 */
export function paginateChapter(host: HTMLElement, chapter: Chapter, index: number, box: PageBox): BookPage[] {
  const text = setAsProse(withoutHeading(chapter));
  if (!text) return [{ kind: "text", chapter: index, opens: true, text: "This chapter has no text." }];

  host.textContent = "";
  host.style.cssText = `width:${box.width}px;height:${box.height}px;column-width:${box.width}px;column-gap:${GAP}px;column-fill:auto`;
  const heading = document.createElement("h3");
  heading.textContent = chapter.title;
  const body = document.createElement("div");
  body.className = "leaf-prose";
  const node = document.createTextNode(text);
  body.append(node);
  host.append(heading, body);

  const words: number[] = [];
  for (const match of text.matchAll(/\S+/g)) words.push(match.index);
  const left = host.getBoundingClientRect().left;
  const range = document.createRange();
  const columnOf = (word: number) => {
    range.setStart(node, words[word]);
    range.setEnd(node, words[word] + 1);
    return Math.floor((range.getBoundingClientRect().left - left + 1) / (box.width + GAP));
  };

  const pages: BookPage[] = [];
  const total = columnOf(words.length - 1) + 1;
  let start = 0;
  let from = 0;
  for (let column = 0; column < total; column++) {
    let lo = from;
    let hi = words.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (columnOf(mid) > column) hi = mid;
      else lo = mid + 1;
    }
    let end = lo < words.length ? words[lo] : text.length;
    if (text[end - 1] === INDENT) end--;
    pages.push({ kind: "text", chapter: index, opens: column === 0, text: text.slice(start, end).replace(/\s+$/, "") });
    start = end;
    from = lo;
  }
  host.textContent = "";
  return pages;
}

export function contentsPages(chapters: number, perPage: number): BookPage[] {
  const pages: BookPage[] = [];
  for (let first = 0; first < chapters; first += perPage) {
    pages.push({ kind: "contents", first, count: Math.min(perPage, chapters - first) });
  }
  return pages;
}

/*
 * Positions count turned leaves. 0 is the closed book and 1 is the opened cover, with the bookplate on
 * the left and page 0 on the right. On narrow screens only the right-hand page is used.
 */
export const rightPage = (position: number, single: boolean) => (single ? position - 1 : 2 * position - 2);
export const leftPage = (position: number, single: boolean) => (single ? -1 : 2 * position - 3);
export const positionOf = (page: number, single: boolean) => (single ? page + 1 : Math.floor((page + 1) / 2) + 1);
export const lastPosition = (pages: number, single: boolean) => positionOf(Math.max(0, pages - 1), single);
