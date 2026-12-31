import type { Book, ReadingProgress } from "../types";

/** Cover width as a share of its height. The rack and the open book share it so one can turn into the other. */
export const COVER_RATIO = 0.69;

export type ReadingStatus = "reading" | "unread" | "finished";
export type TypeFace = "gothic" | "goudy" | "literata";
export type SpineStyle = "ruled" | "label" | "banded";

export interface Binding {
  cloth: string;
  foil: string;
  face: TypeFace;
  spine: SpineStyle;
  motif: string;
  /** Height as a share of the tallest book on the rack. */
  tall: number;
  /** Thickness before the title is taken into account, in pixels at full rack size. */
  thick: number;
}

export interface RackBook {
  key: string;
  title: string;
  author: string;
  description: string | null;
  /** Catalogue record, missing for sample books and for started books that have left the catalogue. */
  record: Book | null;
  editionId: string | null;
  editionLabel: string | null;
  licence: string | null;
  status: ReadingStatus;
  progress: number;
  chapter: number | null;
  lastRead: string | null;
  sample: boolean;
  binding: Binding;
}

type Unbound = Omit<RackBook, "binding"> & { subjects: string[] };

// Bookcloth and stamping foil, paired so lettering keeps at least 4.5:1 contrast.
const CLOTHS: [cloth: string, foil: string][] = [
  ["#00695c", "#ffe08a"],
  ["#b3202c", "#ffe3b0"],
  ["#1d3f8a", "#ffe9b8"],
  ["#f2a81d", "#2a190c"],
  ["#6d2a6b", "#ffd9a0"],
  ["#fbe6bf", "#8c1d2b"],
  ["#00728a", "#fff2c9"],
  ["#bd421c", "#fff0cf"],
  ["#22303f", "#ffc65c"],
  ["#8cc3e8", "#14283a"],
  ["#3a7328", "#fff3bf"],
  ["#f4a7b9", "#4a1026"]
];

// Foil motifs on a 48 by 48 tile, drawn with one stroke weight.
export const MOTIFS: Record<string, string> = {
  leaf: "M24 44V12M24 34C14 34 9 28 9 20C18 20 24 25 24 34M24 27C34 27 39 21 39 13C30 13 24 18 24 27",
  nodes: "M12 13L35 18L22 37ZM12 9a4 4 0 1 0 .01 0M35 14a4 4 0 1 0 .01 0M22 33a4 4 0 1 0 .01 0",
  bell: "M4 36C15 36 16 11 24 11S33 36 44 36M24 11V36M4 41H44",
  steps: "M6 41V32H15V24H24V16H33V8H42V41ZM15 32V41M24 24V41M33 16V41",
  pages: "M24 14C18 9 10 9 6 11V37C10 35 18 35 24 40C30 35 38 35 42 37V11C38 9 30 9 24 14V40",
  arch: "M8 42V24a16 16 0 0 1 32 0V42M16 42V25a8 8 0 0 1 16 0V42M4 42H44",
  wave: "M4 18C9 10 15 10 24 18S39 26 44 18M4 31C9 23 15 23 24 31S39 39 44 31",
  lens: "M18 12a12 12 0 1 0 .01 0M30 12a12 12 0 1 0 .01 0",
  lattice: "M24 5L43 24L24 43L5 24ZM24 15L33 24L24 33L15 24Z"
};

const SUBJECT_MOTIFS: [RegExp, string][] = [
  [/bio|life|nature|botan|ecolog|medic|garden/i, "leaf"],
  [/comput|software|network|data|retriev|engineer|machine/i, "nodes"],
  [/math|statist|probab|geometr/i, "bell"],
  [/econom|market|financ|business/i, "steps"],
  [/educat|learn|teach|languag|literature/i, "pages"],
  [/histor|archit|philosoph|religio|law|politic/i, "arch"],
  [/sea|ocean|travel|adventure|geograph|music/i, "wave"]
];

const FACES: TypeFace[] = ["goudy", "gothic", "literata"];
const SPINES: SpineStyle[] = ["ruled", "label", "ruled", "banded"];

function hash(text: string): number {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 16777619);
  h = Math.imul(h ^ (h >>> 15), 2246822507);
  return (h ^ (h >>> 13)) >>> 0;
}

/** Give every book a binding that stays the same between visits, without repeating a cloth too soon. */
function bind(books: Unbound[]): RackBook[] {
  const recent: number[] = [];
  return books.map(({ subjects, ...book }) => {
    const h = hash(book.key);
    let cloth = h % CLOTHS.length;
    while (recent.includes(cloth)) cloth = (cloth + 1) % CLOTHS.length;
    recent.push(cloth);
    if (recent.length > 7) recent.shift();
    const subject = subjects.join(" ");
    const loose = ["lens", "lattice", "wave", "arch"];
    const motif = SUBJECT_MOTIFS.find(([test]) => test.test(subject))?.[1] ?? loose[(h >>> 4) % loose.length];
    return {
      ...book,
      binding: {
        cloth: CLOTHS[cloth][0],
        foil: CLOTHS[cloth][1],
        face: FACES[(h >>> 8) % FACES.length],
        spine: SPINES[(h >>> 11) % SPINES.length],
        motif,
        tall: 0.84 + ((h >>> 14) % 17) / 100,
        thick: 42 + ((h >>> 19) % 21)
      }
    };
  });
}

/** Covers for books listed away from the rack, such as on Discover. */
export function coverBooks(books: Pick<Unbound, "key" | "title" | "author" | "subjects">[]): RackBook[] {
  return bind(
    books.map((book) => ({
      ...book,
      description: null,
      record: null,
      editionId: null,
      editionLabel: null,
      licence: null,
      status: "unread",
      progress: 0,
      chapter: null,
      lastRead: null,
      sample: false
    }))
  );
}

function chapterOf(progress: ReadingProgress | undefined): number | null {
  const n = Number(progress?.location.match(/^chapter:(\d+)$/)?.[1]);
  return Number.isFinite(n) && n > 0 ? n : null;
}

function statusOf(progress: ReadingProgress | undefined): ReadingStatus {
  if (!progress) return "unread";
  return progress.progress >= 100 ? "finished" : "reading";
}

export interface StrayBook {
  progress: ReadingProgress;
  title: string;
  editionLabel: string | null;
}

/**
 * Turn catalogue records and reading progress into rack books. `strays` are books the reader has
 * started that the catalogue no longer lists but which they may still open.
 */
export function toRackBooks(catalogue: Book[], progress: ReadingProgress[], strays: StrayBook[]): RackBook[] {
  const byEdition = new Map(progress.map((p) => [p.edition_id, p]));
  // Oldest first, so adding a book never changes the bindings of the ones already there.
  const oldestFirst = [...catalogue].sort(
    (a, b) => a.created_at.localeCompare(b.created_at) || a.id.localeCompare(b.id)
  );
  const books: Unbound[] = oldestFirst.map((record) => {
    const started = record.editions
      .map((e) => byEdition.get(e.id))
      .filter((p): p is ReadingProgress => Boolean(p))
      .sort((a, b) => b.updated_at.localeCompare(a.updated_at))[0];
    const edition = record.editions.find((e) => e.id === started?.edition_id) ?? record.editions[0];
    return {
      key: record.id,
      title: record.title,
      author: record.authors.map((a) => a.name).join(", "),
      description: record.description,
      subjects: record.subjects,
      record,
      editionId: edition?.id ?? null,
      editionLabel: edition?.edition_label ?? null,
      licence: edition?.rights ? edition.rights.licence_name : null,
      status: statusOf(started),
      progress: started?.progress ?? 0,
      chapter: chapterOf(started),
      lastRead: started?.updated_at ?? null,
      sample: false
    };
  });
  for (const stray of strays) {
    books.push({
      key: stray.progress.edition_id,
      title: stray.title,
      author: "",
      description: null,
      subjects: [],
      record: null,
      editionId: stray.progress.edition_id,
      editionLabel: stray.editionLabel,
      licence: null,
      status: statusOf(stray.progress),
      progress: stray.progress.progress,
      chapter: chapterOf(stray.progress),
      lastRead: stray.progress.updated_at,
      sample: false
    });
  }
  const rank: Record<ReadingStatus, number> = { reading: 0, unread: 1, finished: 2 };
  return bind(books).sort(
    (a, b) =>
      rank[a.status] - rank[b.status] ||
      (b.lastRead ?? "").localeCompare(a.lastRead ?? "") ||
      a.title.localeCompare(b.title)
  );
}

const SAMPLES: [title: string, author: string, subject: string, description: string][] = [
  ["Pride and Prejudice", "Jane Austen", "Fiction", "Elizabeth Bennet and Mr Darcy misjudge each other, then slowly learn better."],
  ["Moby-Dick", "Herman Melville", "Sea stories", "Ishmael joins a whaling voyage led by a captain bent on revenge."],
  ["On the Origin of Species", "Charles Darwin", "Biology", "The case for evolution by natural selection, built from years of observation."],
  ["Flatland", "Edwin A. Abbott", "Mathematics", "A square living in two dimensions discovers there is a third."],
  ["Middlemarch", "George Eliot", "Fiction", "Ambition, marriage and compromise in a provincial English town."],
  ["The Republic", "Plato", "Philosophy", "Socrates and friends ask what justice is, then design a city to find out."],
  ["The Souls of Black Folk", "W. E. B. Du Bois", "History", "Essays on race, memory and freedom in the United States after emancipation."],
  ["Walden", "Henry David Thoreau", "Nature", "Two years of plain living in a cabin beside a Massachusetts pond."],
  ["The Time Machine", "H. G. Wells", "Machines", "An inventor travels to the year 802,701 and does not like what he finds."]
];

/** Stand-ins for an empty catalogue. They carry no text and are always labelled as samples. */
export function sampleBooks(): RackBook[] {
  return bind(
    SAMPLES.map(([title, author, subject, description]) => ({
      key: `sample:${title}`,
      title,
      author,
      description,
      subjects: [subject],
      record: null,
      editionId: null,
      editionLabel: null,
      licence: null,
      status: "unread",
      progress: 0,
      chapter: null,
      lastRead: null,
      sample: true
    }))
  );
}

export const FACE_FONTS: Record<TypeFace, string> = {
  gothic: '400 100px "League Gothic", "Arial Narrow", sans-serif',
  goudy: '400 100px "Sorts Mill Goudy", Georgia, serif',
  literata: '600 100px "Literata", Georgia, serif'
};

const widths = new Map<string, number>();
let pen: CanvasRenderingContext2D | null = null;

/** Width of the text in ems. Call once the fonts have loaded. */
function measure(text: string, face: TypeFace): number {
  const key = `${face}:${text}`;
  let width = widths.get(key);
  if (width === undefined) {
    pen ??= document.createElement("canvas").getContext("2d");
    if (!pen) return text.length * 0.6;
    pen.font = FACE_FONTS[face];
    width = pen.measureText(text).width / 100 + (face === "gothic" ? 0.02 * text.length : 0);
    widths.set(key, width);
  }
  return width;
}

export interface SpineFit {
  width: number;
  height: number;
  title: string;
  size: number;
  lines: 1 | 2;
}

/** Choose lettering size, line count and thickness so the title fits its spine. */
export function fitSpine(book: Pick<RackBook, "title" | "binding">, rackHeight: number): SpineFit {
  const { face, tall, thick, spine } = book.binding;
  const scale = rackHeight / 250;
  const height = Math.round(rackHeight * tall);
  // What the bands, motif and label leave for the title.
  const room = spine === "banded" ? height * 0.62 : height - 72 - (spine === "label" ? 26 : 0);
  const max = (face === "gothic" ? 30 : 21) * scale;
  const min = face === "gothic" ? 16 : 13;
  const length = measure(book.title, face);
  if (room / length >= min) {
    const size = Math.min(max, room / length);
    return { width: Math.round(Math.max(thick * scale, size * 1.9)), height, title: book.title, size, lines: 1 };
  }
  // Two lines need slack because words do not split evenly.
  const both = room * 2 * 0.8;
  const size = Math.max(min, Math.min(max * 0.8, both / length));
  let title = book.title;
  if (length * size > both) {
    const keep = Math.floor((title.length * both) / (length * size)) - 1;
    title = `${title.slice(0, keep).trimEnd()}…`;
  }
  return { width: Math.round(Math.max(thick * scale, size * 3.1)), height, title, size, lines: 2 };
}

export interface ShelfSlot {
  book: RackBook;
  faceOut: boolean;
  fit: SpineFit;
  width: number;
  /** Extra space before the book; a leaning book needs room at its foot. */
  before: number;
  lean: boolean;
}

export const FACE_GAP = 18;

/**
 * Place books on as many shelves as they need. Books being read face outwards. If the last shelf has
 * room to spare, more of its books turn to face the reader so a small library still fills the rack.
 */
export function layOutShelves(books: RackBook[], shelfWidth: number, rackHeight: number): ShelfSlot[][] {
  const faceOutLimit = shelfWidth < 560 ? 1 : 3;
  let faced = 0;
  const slot = (book: RackBook, faceOut: boolean): ShelfSlot => {
    const fit = fitSpine(book, rackHeight);
    return {
      book,
      faceOut,
      fit,
      width: faceOut ? Math.round(fit.height * COVER_RATIO) : fit.width,
      before: faceOut ? FACE_GAP : 2,
      lean: false
    };
  };
  const used = (row: ShelfSlot[]) => row.reduce((sum, s) => sum + s.width + s.before, FACE_GAP);
  const rows: ShelfSlot[][] = [];
  for (const book of books) {
    const next = slot(book, book.status === "reading" && faced < faceOutLimit);
    if (next.faceOut) faced++;
    const row = rows[rows.length - 1];
    if (row && used([...row, next]) <= shelfWidth) row.push(next);
    else rows.push([next]);
  }

  const last = rows[rows.length - 1];
  if (last) {
    const mostFaced = Math.max(1, Math.ceil((last.length * 2) / 3));
    const everyOther = [...last.keys()].sort((a, b) => (a % 2) - (b % 2) || a - b);
    for (const i of everyOther) {
      if (last[i].faceOut || last.filter((s) => s.faceOut).length >= mostFaced) continue;
      const turned = [...last];
      turned[i] = slot(last[i].book, true);
      if (used(turned) <= shelfWidth) last[i] = turned[i];
    }
    const end = last[last.length - 1];
    const beside = last[last.length - 2];
    if (beside && !end.faceOut && !beside.faceOut && shelfWidth - used(last) > 70) {
      end.lean = true;
      end.before = Math.round(Math.min(beside.fit.height, end.fit.height) * Math.sin((LEAN_DEGREES * Math.PI) / 180)) + 2;
    }
  }
  for (const row of rows) {
    // A cover that follows a spine needs a gap on both sides.
    row.forEach((s, i) => {
      if (i > 0 && row[i - 1].faceOut && !s.faceOut) s.before = FACE_GAP;
    });
  }
  return rows;
}

export const LEAN_DEGREES = 6;

export function describeStatus(book: RackBook): string {
  if (book.sample) return "Sample title";
  if (book.status === "finished") return "Finished";
  if (book.status === "unread") return book.editionId ? "Not started" : "No readable edition yet";
  return `${book.chapter ? `Chapter ${book.chapter}, ` : ""}${Math.round(book.progress)}% read`;
}
