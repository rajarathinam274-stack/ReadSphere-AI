import {
  type KeyboardEvent,
  type PointerEvent,
  type ReactNode,
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState
} from "react";
import { ApiError } from "../api";
import type { ReaderPayload } from "../types";
import { Cover, Spine, bindingVars, motifTile } from "./Bindings";
import {
  type BookPage,
  type PageBox,
  contentsPages,
  lastPosition,
  leftPage,
  paginateChapter,
  positionOf,
  rightPage
} from "./bookPages";
import { COVER_RATIO, describeStatus, type RackBook, type SpineFit } from "./rackBooks";

const BOARD = 6; // how far the boards stand proud of the pages
const PAGE_PAD = { x: 30, top: 30, bottom: 42 };
const CONTENTS_ROW = 34;
const STRIPS = 14;
const SLIDE = "cubic-bezier(.2,.75,.2,1)";

export interface ShelfPlace {
  rect: DOMRect;
  faceOut: boolean;
  fit: SpineFit;
}

interface OpenBookProps {
  book: RackBook;
  readerName: string;
  findPlace: () => ShelfPlace | null;
  loadPages: (editionId: string) => Promise<ReaderPayload>;
  /** Back was pressed: the book should go back to its shelf. */
  recalled: boolean;
  onClosed: () => void;
  onRead: (editionId: string, chapter?: number) => void;
  onDetails: (book: RackBook) => void;
  onBrowse: () => void;
}

interface Turn {
  from: number;
  to: number;
}

interface Size {
  single: boolean;
  width: number;
  height: number;
}

function chooseSize(): Size {
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const single = vw < 820;
  let height = Math.max(430, Math.min(620, vh - (single ? 270 : 220)));
  let width = height * COVER_RATIO;
  const widest = single ? vw - 48 : (vw - 72) / 2;
  if (width > widest) {
    width = widest;
    height = width / COVER_RATIO;
  }
  return { single, width: Math.round(width), height: Math.round(height) };
}

const calm = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const easeInOut = (t: number) => (t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2);

export function OpenBook({ book, readerName, findPlace, loadPages, recalled, onClosed, onRead, onDetails, onBrowse }: OpenBookProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const shadeRef = useRef<HTMLDivElement>(null);
  const bookRef = useRef<HTMLDivElement>(null);
  const blockRef = useRef<HTMLDivElement>(null);
  const leafRef = useRef<HTMLDivElement>(null);
  const measureRef = useRef<HTMLDivElement>(null);
  const nextRef = useRef<HTMLButtonElement>(null);

  const [size, setSize] = useState<Size>(chooseSize);
  const { single, width: W, height: H } = size;
  const box = useMemo<PageBox>(
    () => ({ width: W - BOARD - 2 * PAGE_PAD.x, height: H - 2 * BOARD - PAGE_PAD.top - PAGE_PAD.bottom }),
    [W, H]
  );
  const [place] = useState(findPlace);

  const [payload, setPayload] = useState<ReaderPayload | null>(null);
  const [problem, setProblem] = useState<{ text: string; retry: boolean } | null>(null);
  const [pages, setPages] = useState<BookPage[]>([{ kind: "title" }]);
  const [paginated, setPaginated] = useState(false);

  const [position, setPosition] = useState(0);
  const [turn, setTurn] = useState<Turn | null>(null);
  const [leaving, setLeaving] = useState(false);
  /** Page the reader asked for by name. Two chapters can share a spread, so this says which one they mean. */
  const [aimed, setAimed] = useState<number | null>(null);
  const motion = useRef({ amount: 0, frame: 0, dragging: false, queued: null as number | null });

  // ---- the book's own text ------------------------------------------------------------------

  const fetchPages = useCallback(async () => {
    if (!book.editionId) return;
    setProblem(null);
    try {
      setPayload(await loadPages(book.editionId));
    } catch (err) {
      const refused = err instanceof ApiError && (err.status === 403 || err.status === 404);
      setProblem({
        text: err instanceof ApiError ? err.message : "The pages could not be fetched. Check your connection.",
        retry: !refused
      });
    }
  }, [book.editionId, loadPages]);

  useEffect(() => {
    void fetchPages();
  }, [fetchPages]);

  const chapters = payload?.chapters;

  useEffect(() => {
    let stopped = false;
    setPaginated(false);
    async function layOut() {
      const host = measureRef.current;
      if (!host) return;
      if (!chapters?.length) {
        setPages([{ kind: "title" }, { kind: "message" }]);
        setPaginated(Boolean(chapters) || !book.editionId);
        return;
      }
      await Promise.allSettled([document.fonts.load("15px Literata"), document.fonts.load("24px 'Sorts Mill Goudy'")]);
      const perPage = Math.max(4, Math.floor((box.height - 56) / CONTENTS_ROW));
      const laid: BookPage[] = [{ kind: "title" }, ...contentsPages(chapters.length, perPage)];
      let sliceStart = performance.now();
      for (let i = 0; i < chapters.length; i++) {
        if (stopped) return;
        laid.push(...paginateChapter(host, chapters[i], i, box));
        // Long books are laid out in short bursts so the page turns stay smooth.
        if (performance.now() - sliceStart > 10) {
          setPages([...laid]);
          await new Promise((r) => setTimeout(r));
          sliceStart = performance.now();
        }
      }
      if (stopped) return;
      setPages(laid);
      setPaginated(true);
    }
    void layOut();
    return () => {
      stopped = true;
    };
  }, [chapters, box, book.editionId]);

  const chapterStart = useMemo(() => {
    const starts = new Map<number, number>();
    pages.forEach((p, i) => {
      if (p.kind === "text" && p.opens) starts.set(p.chapter, i);
    });
    return starts;
  }, [pages]);

  // ---- where the book sits ------------------------------------------------------------------

  const pose = useCallback(
    (open: number) => {
      const x = single ? -W / 2 : (-W / 2) * (1 - open);
      return `translate3d(${x}px,0,0) scale(1) rotateX(${4 * (1 - open)}deg) rotateY(${30 * (1 - open)}deg)`;
    },
    [W, single]
  );
  const depth = (open: number) => `scaleZ(${0.66 - 0.54 * open})`;

  const fit = place?.fit;
  const scale = fit ? H / fit.height : 1;
  const thickness = (fit?.width ?? 50) * scale;

  /** The pose that lines the book up exactly with its place on the shelf. */
  const shelfPose = useCallback(() => {
    const now = findPlace();
    const stage = bookRef.current?.parentElement?.getBoundingClientRect();
    if (!now || !stage) return null;
    const edge = now.faceOut ? now.rect.left : now.rect.right;
    const x = edge - (stage.left + stage.width / 2);
    const y = now.rect.top + now.rect.height / 2 - (stage.top + stage.height / 2);
    const s = now.rect.height / H;
    return `translate3d(${x}px,${y}px,0) scale(${s}) rotateX(0deg) rotateY(${now.faceOut ? 0 : 90}deg)`;
  }, [findPlace, H]);

  useLayoutEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog || dialog.open) return;
    dialog.showModal();
    nextRef.current?.focus();
    const start = shelfPose();
    if (calm() || !start) {
      dialog.animate([{ opacity: 0 }, { opacity: 1 }], 160);
      return;
    }
    shadeRef.current?.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 420, easing: "ease-out" });
    dialog.querySelectorAll(".desk-bar").forEach((el) =>
      el.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 260, delay: 420, fill: "backwards" })
    );
    bookRef.current?.animate([{ transform: start }, { transform: pose(0) }], { duration: 760, easing: SLIDE });
    blockRef.current?.animate([{ transform: "scaleZ(1)" }, { transform: depth(0) }], { duration: 760, easing: SLIDE });
  }, [pose, shelfPose]);

  // ---- turning ------------------------------------------------------------------------------

  const last = lastPosition(pages.length, single);
  const rigid = turn !== null && Math.min(turn.from, turn.to) === 0;

  /** Bend the turning leaf. 0 lies on the right, 1 lies on the left. */
  const bend = useCallback(
    (amount: number) => {
      motion.current.amount = amount;
      const leaf = leafRef.current;
      if (!leaf) return;
      const strips = leaf.querySelectorAll<HTMLElement>(".strip");
      if (strips.length === 1) {
        strips[0].style.transform = `rotateY(${-180 * amount}deg)`;
        if (bookRef.current) bookRef.current.style.transform = pose(amount);
        if (blockRef.current) blockRef.current.style.transform = depth(amount);
      } else {
        // The outer edge leads and the spine follows, which curls the sheet between them.
        const root = -180 * amount ** 1.7;
        const tip = -180 * (1 - (1 - amount) ** 1.7);
        const each = (tip - root) / (strips.length - 1);
        strips.forEach((strip, i) => {
          strip.style.transform = `rotateY(${i ? each : root}deg)`;
          const shade = (bendAt: number) => String(0.3 * Math.abs(Math.sin(((root + each * bendAt) * Math.PI) / 180)));
          strip.style.setProperty("--near", shade(i - 0.5));
          strip.style.setProperty("--far", shade(i + 0.5));
        });
      }
      leaf.style.opacity = single && amount > 0.72 ? String(Math.max(0, 1 - (amount - 0.72) / 0.2)) : "1";
    },
    [pose, single]
  );

  const settle = useCallback((at: number) => {
    cancelAnimationFrame(motion.current.frame);
    motion.current.dragging = false;
    setPosition(at);
    setTurn(null);
  }, []);

  const run = useCallback(
    (current: Turn, finish: boolean) => {
      const forward = current.to > current.from;
      const end = finish === forward ? 1 : 0;
      const start = motion.current.amount;
      const cover = Math.min(current.from, current.to) === 0;
      const duration = (cover ? 780 : 640) * Math.max(0.3, Math.abs(end - start));
      const began = performance.now();
      const step = (now: number) => {
        const t = Math.min(1, Math.max(0, (now - began) / duration));
        bend(start + (end - start) * easeInOut(t));
        if (t < 1) motion.current.frame = requestAnimationFrame(step);
        else settle(finish ? current.to : current.from);
      };
      motion.current.frame = requestAnimationFrame(step);
    },
    [bend, settle]
  );

  const begin = useCallback(
    (to: number, drag = false) => {
      const target = Math.max(0, Math.min(last, to));
      if (turn || leaving) {
        if (!drag) motion.current.queued = target;
        return;
      }
      if (target === position) return;
      if (calm()) {
        setPosition(target);
        return;
      }
      motion.current.dragging = drag;
      setTurn({ from: position, to: target });
    },
    [last, leaving, position, turn]
  );

  useLayoutEffect(() => {
    if (!turn) return;
    bend(turn.to > turn.from ? 0 : 1);
    if (!motion.current.dragging) run(turn, true);
    return () => cancelAnimationFrame(motion.current.frame);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- a turn runs once, from the state it began in
  }, [turn]);

  // A page asked for during a turn follows straight after it.
  useEffect(() => {
    const queued = motion.current.queued;
    if (turn || queued === null) return;
    motion.current.queued = null;
    begin(queued);
  }, [turn, begin]);

  const turnBy = (step: 1 | -1) => {
    const base = motion.current.queued ?? turn?.to ?? position;
    begin(base + step);
  };

  // Keep the reader's page when the window changes size.
  useEffect(() => {
    let timer = 0;
    const onResize = () => {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => {
        const next = chooseSize();
        setSize((was) =>
          was.single === next.single && Math.abs(was.width - next.width) < 24 && Math.abs(was.height - next.height) < 60 ? was : next
        );
      }, 150);
    };
    window.addEventListener("resize", onResize);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("resize", onResize);
    };
  }, []);

  const keep = useRef<{ chapter: number | null; page: number }>({ chapter: null, page: 0 });
  const visiblePage = position === 0 ? -1 : single ? rightPage(position, true) : Math.max(0, leftPage(position, false));
  const shownPages = position === 0 ? [] : single ? [pages[visiblePage]] : [pages[leftPage(position, false)], pages[rightPage(position, false)]];
  const aimedPage = aimed === null ? undefined : pages[aimed];
  const textPage = [aimedPage && shownPages.includes(aimedPage) ? aimedPage : undefined, ...shownPages].find(
    (p): p is Extract<BookPage, { kind: "text" }> => p?.kind === "text"
  );

  useEffect(() => {
    if (paginated) keep.current = { chapter: textPage?.chapter ?? null, page: visiblePage };
  }, [paginated, textPage?.chapter, visiblePage]);

  useEffect(() => {
    // Runs when a new layout is ready: page numbers have changed, so go back to the same chapter.
    if (!paginated || position === 0) return;
    const { chapter, page } = keep.current;
    const target = chapter !== null ? chapterStart.get(chapter) : Math.min(page, pages.length - 1);
    if (target !== undefined) setPosition(Math.max(1, positionOf(target, single)));
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only a change of page size moves the reader
  }, [box, single]);

  // ---- leaving ------------------------------------------------------------------------------

  const putBack = useCallback(async () => {
    if (leaving) return;
    setLeaving(true);
    cancelAnimationFrame(motion.current.frame);
    motion.current.queued = null;
    const dialog = dialogRef.current;
    const wait = (a?: Animation) => a?.finished.catch(() => undefined);
    if (calm()) {
      await wait(dialog?.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 140, fill: "forwards" }));
      dialog?.close();
      onClosed();
      return;
    }
    dialog?.querySelectorAll(".desk-bar").forEach((el) => el.animate([{ opacity: 0 }], { duration: 140, fill: "forwards" }));
    if (position > 0 || turn) {
      motion.current.dragging = true; // the closing cover is driven here, not by the turn effect
      setPosition(Math.max(1, position));
      setTurn({ from: Math.max(1, position), to: 0 });
      await new Promise((r) => requestAnimationFrame(r));
      await new Promise<void>((done) => {
        const began = performance.now();
        const step = (now: number) => {
          const t = Math.min(1, Math.max(0, (now - began) / 460));
          bend(1 - easeInOut(t));
          if (t < 1) requestAnimationFrame(step);
          else done();
        };
        requestAnimationFrame(step);
      });
    }
    const end = shelfPose();
    const options: KeyframeAnimationOptions = { duration: 480, easing: "cubic-bezier(.5,0,.2,1)", fill: "forwards" };
    shadeRef.current?.animate([{ opacity: 1 }, { opacity: 0 }], options);
    blockRef.current?.animate([{ transform: depth(0) }, { transform: "scaleZ(1)" }], options);
    await wait(
      end
        ? bookRef.current?.animate([{ transform: pose(0) }, { transform: end }], options)
        : bookRef.current?.animate([{ opacity: 1 }, { opacity: 0 }], options)
    );
    dialog?.close();
    onClosed();
  }, [bend, leaving, onClosed, pose, position, shelfPose, turn]);

  useEffect(() => {
    if (recalled) void putBack();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- one recall, one return
  }, [recalled]);

  function onKeyDown(e: KeyboardEvent) {
    const step = { ArrowRight: 1, PageDown: 1, ArrowLeft: -1, PageUp: -1 }[e.key];
    if (step) {
      e.preventDefault();
      turnBy(step as 1 | -1);
    } else if (e.key === "Home") begin(0);
    else if (e.key === "End") begin(last);
  }

  // ---- turning by hand ----------------------------------------------------------------------

  const hold = useRef<{ x: number; at: number; side: 1 | -1; moved: boolean } | null>(null);

  function onPointerDown(e: PointerEvent<HTMLDivElement>) {
    if (e.button !== 0 || turn || leaving || (e.target as HTMLElement).closest("button")) return;
    const area = e.currentTarget.getBoundingClientRect();
    const fromMiddle = e.clientX - (area.left + area.width / 2);
    if (Math.abs(fromMiddle) > (position > 0 && !single ? W : W / 2)) return;
    // Two pages: each side turns its own leaf. One page: the outer fifth on the left goes back.
    const back = position > 0 && fromMiddle < (single ? -W * 0.3 : 0);
    hold.current = { x: e.clientX, at: performance.now(), side: back ? -1 : 1, moved: false };
    e.currentTarget.setPointerCapture(e.pointerId);
  }

  function onPointerMove(e: PointerEvent<HTMLDivElement>) {
    const held = hold.current;
    if (!held) return;
    const dx = e.clientX - held.x;
    if (!held.moved && Math.abs(dx) > 7) {
      held.moved = true;
      held.side = dx < 0 ? 1 : -1;
      begin(position + held.side, true);
    }
    if (held.moved && motion.current.dragging && turn) {
      const travel = Math.max(0, Math.min(1, (-dx * held.side) / (W * (single ? 0.9 : 1.7))));
      bend(held.side === 1 ? travel : 1 - travel);
    }
  }

  function onPointerUp(e: PointerEvent<HTMLDivElement>) {
    const held = hold.current;
    hold.current = null;
    if (!held) return;
    if (!held.moved) {
      if (e.type === "pointerup") turnBy(held.side);
      return;
    }
    if (!turn || !motion.current.dragging) return;
    motion.current.dragging = false;
    const travelled = held.side === 1 ? motion.current.amount : 1 - motion.current.amount;
    const flicked = performance.now() - held.at < 260 && travelled > 0.05;
    run(turn, e.type === "pointerup" && (travelled > 0.32 || flicked));
  }

  // ---- drawing ------------------------------------------------------------------------------

  const goToPage = (page: number) => {
    setAimed(page);
    begin(positionOf(page, single));
  };

  function renderPage(index: number): ReactNode {
    const page = pages[index];
    if (!page) return null;
    if (page.kind === "title") {
      return (
        <div className="title-page">
          <h3>{book.title}</h3>
          {book.author && <p className="title-author">{book.author}</p>}
          {book.description && <p className="title-about">{book.description}</p>}
          <p className="title-imprint">
            {[book.editionLabel, book.licence, payload?.attribution_text].filter(Boolean).join(". ")}
          </p>
        </div>
      );
    }
    if (page.kind === "message") {
      const text = book.sample
        ? "This is a sample title, so there is no text inside. Books added to the catalogue open here with their own pages."
        : !book.editionId
          ? "The catalogue has a record of this book, but no edition of it can be read yet."
          : problem
            ? problem.text
            : payload
              ? "This edition has no chapters yet."
              : "Fetching the pages…";
      return (
        <div className="message-page">
          <p>{text}</p>
          {problem?.retry && (
            <button type="button" onClick={() => void fetchPages()}>
              Try again
            </button>
          )}
        </div>
      );
    }
    if (page.kind === "contents") {
      return (
        <div className="contents-page">
          <h3>{page.first === 0 ? "Contents" : "Contents, continued"}</h3>
          <ol>
            {chapters?.slice(page.first, page.first + page.count).map((c, i) => {
              const start = chapterStart.get(page.first + i);
              return (
                <li key={c.id}>
                  <button type="button" disabled={start === undefined} onClick={() => start !== undefined && goToPage(start)}>
                    <span className="contents-number">{c.chapter_number}</span>
                    <span className="contents-title">{c.title}</span>
                    <span className="contents-folio">{start !== undefined ? start + 1 : ""}</span>
                  </button>
                </li>
              );
            })}
          </ol>
        </div>
      );
    }
    return (
      <>
        <div className="leaf-text" style={{ width: box.width, height: box.height }}>
          {page.opens && <h3>{chapters?.[page.chapter]?.title}</h3>}
          <div className="leaf-prose">{page.text}</div>
        </div>
        <span className="folio">{index + 1}</span>
      </>
    );
  }

  const paper = (index: number | null, side: "left" | "right") => (
    <div className={`paper is-${side}`} style={{ width: W - BOARD, height: H - 2 * BOARD }}>
      <div className="paper-area" style={{ padding: `${PAGE_PAD.top}px ${PAGE_PAD.x}px ${PAGE_PAD.bottom}px` }}>
        {index !== null && renderPage(index)}
      </div>
    </div>
  );

  const bookplate = (
    <div className="endpaper">
      <div className="endpaper-pattern" style={{ backgroundImage: motifTile(book.binding.motif, book.binding.cloth) }} />
      <div className="bookplate">
        <span>From the shelves of</span>
        <strong>{readerName}</strong>
      </div>
    </div>
  );

  const insideCover = (at: number) => (
    <div className="board is-inside" style={bindingVars(book)}>
      {bookplate}
      {at > 1 && !single && paper(leftPage(at, false), "left")}
    </div>
  );

  const low = turn ? Math.min(turn.from, turn.to) : position;
  const high = turn ? Math.max(turn.from, turn.to) : position;

  const strips = (index: number, front: ReactNode, back: ReactNode, count: number, stripWidth: number): ReactNode => (
    <div className="strip" style={{ left: index ? stripWidth : 0, width: stripWidth }}>
      <div className="strip-face">
        <div style={{ left: -index * stripWidth }} className="strip-sheet">
          {front}
        </div>
      </div>
      <div className="strip-face is-back">
        <div style={{ right: -index * stripWidth }} className="strip-sheet">
          {back}
        </div>
      </div>
      {index + 1 < count && strips(index + 1, front, back, count, stripWidth)}
    </div>
  );

  const readingChapter = textPage && chapters ? chapters[textPage.chapter] : null;
  const canRead = Boolean(book.editionId && chapters?.length);
  let action: { label: string; run: () => void } | null = null;
  if (canRead && book.editionId) {
    const id = book.editionId;
    const firstChapter = chapters![0].chapter_number;
    if (readingChapter && readingChapter.chapter_number !== book.chapter) {
      action = { label: `Read from chapter ${readingChapter.chapter_number}`, run: () => onRead(id, readingChapter.chapter_number) };
    } else if (book.status === "reading") {
      action = { label: book.chapter ? `Resume chapter ${book.chapter}` : "Resume reading", run: () => onRead(id) };
    } else if (book.status === "finished") {
      action = { label: "Open in reader", run: () => onRead(id) };
    } else {
      action = { label: "Start reading", run: () => onRead(id, firstChapter) };
    }
  }

  const savedIndex = chapters?.findIndex((c) => c.chapter_number === book.chapter) ?? -1;
  const savedPage = book.status === "reading" ? chapterStart.get(savedIndex) : undefined;
  const atSaved = savedPage !== undefined && position === positionOf(savedPage, single);

  let where = "Front cover";
  if (position > 0) {
    if (readingChapter) where = `Chapter ${readingChapter.chapter_number}, page ${pages.indexOf(textPage!) + 1} of ${pages.length}`;
    else if (shownPages.some((p) => p?.kind === "contents")) where = "Contents";
    else where = shownPages.some((p) => p?.kind === "title") ? "Title page" : "Inside the book";
  }

  return (
    <dialog
      ref={dialogRef}
      className="desk"
      aria-label={book.title}
      onCancel={(e) => {
        e.preventDefault();
        void putBack();
      }}
      onKeyDown={onKeyDown}
    >
      <div className="desk-shade" ref={shadeRef} />
      <div className="desk-layout">
        <div className="desk-bar desk-head">
          <div className="min-w-0">
            <h2 className="truncate text-base font-semibold text-slate-100">{book.title}</h2>
            <p className="truncate text-sm text-slate-300">
              {[book.author, describeStatus(book)].filter(Boolean).join(", ")}
            </p>
          </div>
          <button type="button" className="desk-button" onClick={() => void putBack()}>
            Put back
          </button>
        </div>

        <div
          className="desk-stage"
          style={{ height: H + 48 }}
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerUp}
          onPointerCancel={onPointerUp}
        >
          <div className="desk-book" ref={bookRef} style={{ width: W, height: H, marginTop: -H / 2, transform: pose(low > 0 ? 1 : 0) }}>
            <div className="book-block" ref={blockRef} style={{ ...bindingVars(book), transform: depth(low > 0 ? 1 : 0) }}>
              <div className="block-back" style={{ transform: `translateZ(${-thickness}px)` }} />
              <div className="block-spine" style={{ width: thickness, transform: `translateZ(${-thickness}px) rotateY(-90deg)` }}>
                {fit && (
                  <div style={{ transform: `scale(${scale})`, transformOrigin: "0 0" }}>
                    <Spine book={book} fit={fit} />
                  </div>
                )}
              </div>
              <div className="block-pages is-fore" style={{ width: thickness, top: BOARD, bottom: BOARD, left: W - BOARD }} />
              <div className="block-pages is-head" style={{ height: thickness, top: BOARD, right: BOARD, transform: `translateZ(${-thickness}px) rotateX(90deg)` }} />
              <div className="block-pages is-foot" style={{ height: thickness, bottom: BOARD, right: BOARD, transform: `translateZ(${-thickness}px) rotateX(-90deg)` }} />
            </div>

            {low > 0 && !single && <div className="side is-left">{insideCover(low)}</div>}
            <div className="side is-right">
              {high === 0 ? (
                <div className="board">
                  <Cover book={book} />
                </div>
              ) : (
                <div className="page-well">{paper(rightPage(high, single), "right")}</div>
              )}
            </div>

            {turn && (
              <div
                className={`leaf ${rigid ? "is-cover" : ""}`}
                ref={leafRef}
                aria-hidden="true"
                {...({ inert: "" } as object)}
                style={
                  rigid
                    ? { top: 0, width: W, height: H }
                    : { top: BOARD, width: W - BOARD, height: H - 2 * BOARD }
                }
              >
                {rigid
                  ? strips(
                      0,
                      <div className="board" style={{ width: W, height: H }}>
                        <Cover book={book} />
                      </div>,
                      <div style={{ width: W, height: H }}>{insideCover(high)}</div>,
                      1,
                      W
                    )
                  : strips(
                      0,
                      paper(rightPage(low, single), "right"),
                      paper(single ? null : leftPage(high, false), "left"),
                      STRIPS,
                      (W - BOARD) / STRIPS
                    )}
              </div>
            )}
          </div>
        </div>

        <div className="desk-bar desk-foot">
          <div className="flex items-center justify-center gap-2">
            <button type="button" className="desk-button" disabled={position === 0 && !turn} onClick={() => turnBy(-1)}>
              {position === 1 ? "Close cover" : "Previous page"}
            </button>
            <button type="button" ref={nextRef} className="desk-button" disabled={position >= last && !turn} onClick={() => turnBy(1)}>
              {position === 0 ? "Open cover" : "Next page"}
            </button>
          </div>
          <p role="status" className="text-center text-sm tabular-nums text-slate-300">
            {where}
          </p>
          <div className="flex flex-wrap items-center justify-center gap-2">
            {savedPage !== undefined && !atSaved && (
              <button type="button" className="desk-button" onClick={() => goToPage(savedPage)}>
                Turn to my place
              </button>
            )}
            {action && (
              <button type="button" className="desk-button is-primary" onClick={action.run}>
                {action.label}
              </button>
            )}
            {!action && book.sample && (
              <button type="button" className="desk-button is-primary" onClick={onBrowse}>
                Go to Discover
              </button>
            )}
            {!action && book.record && (problem || !book.editionId || (chapters && !chapters.length)) && (
              <button type="button" className="desk-button is-primary" onClick={() => onDetails(book)}>
                Details and rights
              </button>
            )}
          </div>
        </div>
      </div>
      <div ref={measureRef} className="leaf-text leaf-measure" aria-hidden="true" />
    </dialog>
  );
}
