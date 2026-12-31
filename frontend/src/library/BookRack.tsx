import { type KeyboardEvent, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Cover, Spine, bindingVars } from "./Bindings";
import { FACE_GAP, LEAN_DEGREES, describeStatus, layOutShelves, type RackBook } from "./rackBooks";

const FIRST_SHELVES = 4;

interface BookRackProps {
  books: RackBook[];
  /** The book that is off the shelf; its place stays empty. */
  takenKey: string | null;
  onPick: (book: RackBook) => void;
}

export function BookRack({ books, takenKey, onPick }: BookRackProps) {
  const rackRef = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const [showAll, setShowAll] = useState(false);

  useLayoutEffect(() => {
    const el = rackRef.current;
    if (!el) return;
    const read = () => setWidth(el.clientWidth);
    read();
    const observer = new ResizeObserver(read);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const narrow = width < 560;
  const inset = narrow ? 8 : 22;
  // A library that fits on one shelf gets a taller one.
  const { shelves, height } = useMemo(() => {
    const room = width - 2 * inset;
    const [tall, usual] = narrow ? [230, 200] : [310, 262];
    if (!width) return { shelves: [], height: usual };
    const single = layOutShelves(books, room, tall);
    return single.length === 1 ? { shelves: single, height: tall } : { shelves: layOutShelves(books, room, usual), height: usual };
  }, [books, width, inset, narrow]);
  const shown = showAll ? shelves : shelves.slice(0, FIRST_SHELVES);
  const hidden = shelves.slice(shown.length).reduce((n, row) => n + row.length, 0);

  function moveAlong(e: KeyboardEvent<HTMLDivElement>) {
    const all = [...e.currentTarget.querySelectorAll<HTMLButtonElement>("[data-book]")];
    const at = all.indexOf(document.activeElement as HTMLButtonElement);
    if (at < 0) return;
    const to = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: all.length - 1 }[e.key];
    if (to === undefined) return;
    e.preventDefault();
    all[Math.max(0, Math.min(all.length - 1, to))].focus();
  }

  return (
    <div className="rack">
      <div className="rack-top" />
      <div className="rack-frame" ref={rackRef} role="group" aria-label="Book rack" onKeyDown={moveAlong}>
        {shown.map((row, r) => (
          <div className="shelf" key={r}>
            <div className="bay" style={{ height: height + (narrow ? 34 : 46), padding: `0 ${inset}px` }}>
              <span className="shelf-floor" aria-hidden="true" />
              {row.map((slot, i) => {
                const { book, faceOut, fit } = slot;
                // Books nearest the middle overlap their neighbours, as they would from where you stand.
                const middle = (row.length - 1) / 2;
                return (
                  <button
                    key={book.key}
                    type="button"
                    data-book={book.key}
                    data-rack={height}
                    className={`shelved ${faceOut ? "is-faced" : ""} ${takenKey === book.key ? "is-taken" : ""}`}
                    aria-label={`${book.title}${book.author ? ` by ${book.author}` : ""}. ${describeStatus(book)}. Take from the rack`}
                    onClick={() => onPick(book)}
                    style={{
                      ...bindingVars(book),
                      width: slot.width,
                      height: fit.height,
                      marginLeft: i === 0 ? FACE_GAP / 2 : slot.before,
                      zIndex: 50 - Math.round(Math.abs(i - middle))
                    }}
                  >
                    <span className="shelved-body" aria-hidden="true" style={slot.lean ? { rotate: `-${LEAN_DEGREES}deg` } : undefined}>
                      {book.status === "reading" && <span className="marker" />}
                      <span className="block-top" />
                      {i < middle && <span className="block-side is-right" />}
                      {i > middle && <span className="block-side is-left" />}
                      <span className="block-front">{faceOut ? <Cover book={book} /> : <Spine book={book} fit={fit} />}</span>
                    </span>
                  </button>
                );
              })}
            </div>
            <div className="shelf-edge" />
          </div>
        ))}
        {!width && <div className="bay" style={{ height: 300 }} />}
      </div>
      {hidden > 0 && (
        <button type="button" className="rack-more" onClick={() => setShowAll(true)}>
          Show {hidden} more {hidden === 1 ? "book" : "books"}
        </button>
      )}
      <div className="rack-foot" />
    </div>
  );
}

/** Empty shelves with blank spines, shown while the catalogue loads. */
export function RackPlaceholder() {
  const blanks = [54, 46, 62, 50, 70, 44, 58, 48, 64, 52];
  return (
    <div className="rack" role="status">
      <span className="sr-only">Loading your books</span>
      <div className="rack-top" />
      <div className="rack-frame">
        <div className="bay" style={{ height: 308, padding: "0 30px", gap: 2 }}>
          {blanks.map((w, i) => (
            <span key={i} className="blank-spine" style={{ width: w, height: 262 * (0.84 + ((i * 7) % 16) / 100) }} />
          ))}
        </div>
        <div className="shelf-edge" />
      </div>
      <div className="rack-foot" />
    </div>
  );
}
