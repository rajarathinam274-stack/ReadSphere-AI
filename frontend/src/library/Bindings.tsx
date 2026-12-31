import type { CSSProperties } from "react";
import { MOTIFS, type RackBook, type SpineFit } from "./rackBooks";

const bindingVars = (book: RackBook) =>
  ({ "--cloth": book.binding.cloth, "--foil": book.binding.foil }) as CSSProperties;

/** A repeating pattern of the book's motif in one colour, as a CSS background image. */
export function motifTile(motif: string, colour: string): string {
  const path = `<path d='${MOTIFS[motif]}'/>`;
  const svg =
    `<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100' fill='none' stroke='${colour}' stroke-width='1.9' ` +
    `stroke-linecap='round' stroke-linejoin='round'><g transform='translate(1 1)'>${path}</g><g transform='translate(51 51)'>${path}</g></svg>`;
  return `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;
}

export function Spine({ book, fit }: { book: RackBook; fit: SpineFit }) {
  const { face, spine, motif } = book.binding;
  return (
    <span
      className={`spine spine-${spine} face-${face}`}
      style={{ ...bindingVars(book), width: fit.width, height: fit.height }}
    >
      <span className="spine-title" style={{ fontSize: fit.size, whiteSpace: fit.lines === 1 ? "nowrap" : "normal" }}>
        {fit.title}
      </span>
      <svg className="spine-motif" viewBox="0 0 48 48" aria-hidden="true">
        <path d={MOTIFS[motif]} />
      </svg>
    </span>
  );
}

function coverTitleSize(title: string, face: RackBook["binding"]["face"]): number {
  const longest = Math.max(...title.split(/\s+/).map((w) => w.length));
  const base = title.length < 16 ? 14 : title.length < 34 ? 11.5 : title.length < 60 ? 9 : 7;
  const gothic = face === "gothic";
  const letter = { gothic: 0.42, goudy: 0.54, literata: 0.64 }[face];
  return Math.min(base * (gothic ? 1.35 : 1), 60 / (longest * letter));
}

/** Front board. All sizes are relative to its own width, so the rack and the open book match exactly. */
export function Cover({ book }: { book: RackBook }) {
  return (
    <span className={`cover face-${book.binding.face}`} style={{ ...bindingVars(book), backgroundImage: motifTile(book.binding.motif, book.binding.foil) }}>
      <span className="cover-panel">
        <span className="cover-title" style={{ fontSize: `${coverTitleSize(book.title, book.binding.face)}cqw` }}>
          {book.title}
        </span>{" "}
        {book.author && <span className="cover-author">{book.author}</span>}
      </span>
    </span>
  );
}

export { bindingVars };
