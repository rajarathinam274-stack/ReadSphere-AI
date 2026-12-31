import { type CSSProperties, type MouseEvent, memo, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { ApiError } from "../api";
import type { Chapter, Highlight } from "../types";
import {
  type Passage,
  type Word,
  bodyStart,
  lastWhere,
  locate,
  rangeOf,
  samePassage,
  selectedPassage,
  splitParagraphs,
  splitWords
} from "./passages";

export type HighlightColour = Highlight["color"];

const COLOURS: { name: HighlightColour; mark: string; swatch: string }[] = [
  { name: "amber", mark: "bg-amber-500/40", swatch: "bg-amber-400" },
  { name: "emerald", mark: "bg-emerald-500/40", swatch: "bg-emerald-400" },
  { name: "sky", mark: "bg-sky-500/40", swatch: "bg-sky-400" },
  { name: "rose", mark: "bg-rose-500/40", swatch: "bg-rose-400" }
];
const LONGEST = 4000; // characters the server keeps for one highlight

interface Mark extends Passage {
  highlight: Highlight;
}

interface ReadingTextProps {
  chapter: Chapter;
  /** This chapter's highlights, newest first. */
  highlights: Highlight[];
  /** The colour Enter uses. */
  colour: HighlightColour;
  style: CSSProperties;
  /** Save a passage, in place of `old` when its colour is being changed. */
  onHighlight: (passage: Passage, colour: HighlightColour, old?: Highlight) => Promise<void>;
  onRemove: (highlight: Highlight) => Promise<void>;
  onStep: (step: 1 | -1) => void;
  /** A highlight to go to, chosen from the list. */
  sought: Highlight | null;
  onArrive: () => void;
}

/** One paragraph, cut where highlights begin and end. Where they overlap the newest is on top. */
function runs(text: string, { start, end }: Passage, marks: Mark[]) {
  const here = marks.filter((m) => m.start < end && m.end > start);
  if (!here.length) return text.slice(start, end);
  const cuts = [...new Set([start, end, ...here.flatMap((m) => [Math.max(start, m.start), Math.min(end, m.end)])])].sort((a, b) => a - b);
  return cuts.slice(0, -1).map((from, i) => {
    const words = text.slice(from, cuts[i + 1]);
    const mark = here.find((m) => m.start <= from && m.end >= cuts[i + 1]);
    if (!mark) return words;
    const { mark: tint } = COLOURS.find((c) => c.name === mark.highlight.color) ?? COLOURS[0];
    return (
      <mark key={from} data-highlight={mark.highlight.id} className={`cursor-pointer rounded-sm text-inherit ${tint}`}>
        {words}
      </mark>
    );
  });
}

const Paragraphs = memo(({ text, paragraphs, marks }: { text: string; paragraphs: Passage[]; marks: Mark[] }) => (
  <>
    {paragraphs.map((p) => (
      <p key={p.start} data-at={p.start} className="mb-[1em] whitespace-pre-wrap break-words">
        {runs(text, p, marks)}
      </p>
    ))}
  </>
));

/** A chapter's text. Passages picked with a pointer or with the keyboard can be highlighted where they stand. */
export function ReadingText({ chapter, highlights, colour, style, onHighlight, onRemove, onStep, sought, onArrive }: ReadingTextProps) {
  const text = chapter.content_text;
  const paragraphs = useMemo(() => splitParagraphs(text, bodyStart(chapter)), [text, chapter]);
  const marks = useMemo<Mark[]>(
    () =>
      highlights.flatMap((highlight) => {
        const found = locate(text, highlight);
        return found ? [{ ...found, highlight }] : [];
      }),
    [text, highlights]
  );

  const wrapRef = useRef<HTMLDivElement>(null);
  const bodyRef = useRef<HTMLDivElement>(null);
  const barRef = useRef<HTMLDivElement>(null);

  /** The passage the highlight bar is about. The page's own selection always shows the same words. */
  const [picked, setPicked] = useState<Passage | null>(null);
  const pickedNow = useRef<Passage | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [spoken, setSpoken] = useState("");
  const onMark = marks.find((m) => samePassage(m, picked))?.highlight;

  const pick = useCallback((passage: Passage | null) => {
    pickedNow.current = passage;
    setPicked(passage);
    setProblem(null);
  }, []);

  /** Pick from code: the page's selection has to be moved to match. */
  const choose = useCallback(
    (passage: Passage | null) => {
      const body = bodyRef.current!;
      if (passage || barRef.current?.contains(document.activeElement)) body.focus({ preventScroll: true });
      const selection = window.getSelection();
      selection?.removeAllRanges();
      const range = passage && rangeOf(body, passage);
      if (range) selection?.addRange(range);
      pick(passage);
    },
    [pick]
  );

  // ---- picking with a pointer ---------------------------------------------------------------

  useEffect(() => {
    let timer = 0;
    let held = false;
    const read = () => {
      const body = bodyRef.current;
      if (held || busy.current || !body) return;
      const passage = selectedPassage(body, text);
      if (samePassage(passage, pickedNow.current)) return;
      cursor.current = null;
      pick(passage);
    };
    const soon = () => {
      window.clearTimeout(timer);
      timer = window.setTimeout(read, 120);
    };
    // Wait for a mouse to finish its drag, and never let a tap on the bar count as letting go of the passage.
    const down = (e: PointerEvent) => {
      held = e.pointerType === "mouse" || Boolean(barRef.current?.contains(e.target as Node));
    };
    const up = () => {
      held = false;
      soon();
    };
    document.addEventListener("selectionchange", soon);
    document.addEventListener("pointerdown", down);
    document.addEventListener("pointerup", up);
    document.addEventListener("pointercancel", up);
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener("selectionchange", soon);
      document.removeEventListener("pointerdown", down);
      document.removeEventListener("pointerup", up);
      document.removeEventListener("pointercancel", up);
    };
  }, [pick, text]);

  function onTextClick(e: MouseEvent) {
    const id = (e.target as HTMLElement).closest<HTMLElement>("[data-highlight]")?.dataset.highlight;
    const mark = marks.find((m) => m.highlight.id === id);
    if (!mark || !window.getSelection()?.isCollapsed) return;
    cursor.current = null;
    choose({ start: mark.start, end: mark.end });
  }

  useEffect(() => {
    if (!sought) return;
    const passage = locate(text, sought);
    if (passage) {
      cursor.current = null;
      choose(passage);
      const top = rangeOf(bodyRef.current!, passage)?.getBoundingClientRect().top ?? 0;
      window.scrollBy(0, top - window.innerHeight / 3);
    } else {
      setSpoken("That passage is no longer in this chapter.");
    }
    onArrive();
  }, [sought, text, choose, onArrive]);

  // ---- picking with the keyboard ------------------------------------------------------------

  /** Words between which the keyboard is picking, or null when it is not. */
  const cursor = useRef<{ anchor: number; focus: number } | null>(null);
  const words = useRef<Word[] | null>(null);

  function firstWordInView(list: Word[]): number {
    const body = bodyRef.current!;
    const above = lastWhere(list.length, (i) => (rangeOf(body, list[i])?.getBoundingClientRect().top ?? 0) < 8);
    return Math.min(above + 1, list.length - 1);
  }

  function moveWords(key: string, extend: boolean) {
    const list = (words.current ??= splitWords(text, paragraphs));
    if (!list.length) return;
    const now = pickedNow.current;
    if (!cursor.current && now) {
      cursor.current = {
        anchor: lastWhere(list.length, (i) => list[i].start <= now.start),
        focus: lastWhere(list.length, (i) => list[i].start < now.end)
      };
    }
    let { anchor, focus } = cursor.current ?? { anchor: -1, focus: -1 };
    if (focus < 0) {
      anchor = focus = firstWordInView(list);
    } else {
      const step = key === "ArrowRight" || key === "ArrowDown" ? 1 : -1;
      if (key === "ArrowRight" || key === "ArrowLeft") {
        focus += step;
      } else {
        // Up and down go by paragraph: to its near edge first when extending or going up, then on to the next one.
        const edge = (from: number) => {
          while (list[from + step]?.paragraph === list[from].paragraph) from += step;
          return from;
        };
        const own = edge(focus);
        if (extend) focus = own === focus && list[own + step] ? edge(own + step) : own;
        else if (step === 1) focus = own + 1;
        else focus = own === focus && list[own - 1] ? edge(own - 1) : own;
      }
      focus = Math.max(0, Math.min(list.length - 1, focus));
      if (!extend) anchor = focus;
    }
    const passage = { start: list[Math.min(anchor, focus)].start, end: list[Math.max(anchor, focus)].end };
    choose(passage);
    cursor.current = { anchor, focus };
    setSpoken(text.slice(passage.start, passage.end).slice(-200));
    const rect = rangeOf(bodyRef.current!, list[focus])?.getBoundingClientRect();
    if (rect && (rect.top < 0 || rect.bottom > window.innerHeight - 80)) window.scrollBy(0, rect.top - window.innerHeight / 3);
  }

  function onKeyDown(e: KeyboardEvent) {
    if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey) return;
    const target = e.target as HTMLElement;
    if (target.closest?.("input, textarea, select, dialog")) return;
    if (e.key === "Escape" && picked) {
      e.preventDefault();
      cursor.current = null;
      choose(null);
    } else if (e.key === "Enter" && picked && !target.closest?.("button, a, summary")) {
      e.preventDefault();
      void save(colour);
    } else if (/^Arrow/.test(e.key)) {
      if (e.shiftKey || cursor.current) {
        e.preventDefault();
        moveWords(e.key, e.shiftKey);
      } else if (!picked && !e.repeat && (e.key === "ArrowLeft" || e.key === "ArrowRight")) {
        e.preventDefault();
        onStep(e.key === "ArrowRight" ? 1 : -1);
      }
    }
  }
  const latestKeyDown = useRef(onKeyDown);
  latestKeyDown.current = onKeyDown;
  useEffect(() => {
    const listen = (e: KeyboardEvent) => latestKeyDown.current(e);
    window.addEventListener("keydown", listen);
    return () => window.removeEventListener("keydown", listen);
  }, []);

  // ---- the highlight bar --------------------------------------------------------------------

  const busy = useRef(false);

  async function act(work: () => Promise<void>, done: string, failed: string) {
    if (busy.current) return;
    busy.current = true;
    setProblem(null);
    try {
      await work();
      if (!bodyRef.current) return; // the reader has moved on to another chapter
      cursor.current = null;
      choose(null);
      setSpoken(done);
    } catch (err) {
      if (!bodyRef.current) return;
      choose(pickedNow.current); // signing in again takes the page's selection away
      setProblem(err instanceof ApiError ? err.message : failed);
    } finally {
      busy.current = false;
    }
  }

  async function save(as: HighlightColour) {
    if (!picked) return;
    if (picked.end - picked.start > LONGEST) {
      setProblem("That passage is too long. A highlight can hold 4,000 characters.");
      return;
    }
    await act(
      async () => {
        if (onMark?.color !== as) await onHighlight(picked, as, onMark);
      },
      `Highlighted in ${as}.`,
      "The highlight was not saved. Check your connection and try again."
    );
  }

  // The bar goes just under the passage, or above it near the foot of the screen, and never off the screen.
  useLayoutEffect(() => {
    const place = () => {
      const wrap = wrapRef.current;
      const bar = barRef.current;
      const lines = picked && bodyRef.current && rangeOf(bodyRef.current, picked)?.getClientRects();
      if (!wrap || !bar || !lines?.length) return;
      const line = lines[lines.length - 1];
      const area = wrap.getBoundingClientRect();
      const lowest = window.innerHeight - bar.offsetHeight - 8;
      const above = lines[0].top - bar.offsetHeight - 8;
      const top = line.bottom + 8 <= lowest ? line.bottom + 8 : above >= 0 ? above : lowest;
      bar.style.top = `${top - area.top}px`;
      bar.style.left = `${Math.max(0, Math.min(line.right - area.left - bar.offsetWidth / 2, area.width - bar.offsetWidth))}px`;
    };
    place();
    const watch = new ResizeObserver(place);
    if (bodyRef.current) watch.observe(bodyRef.current);
    return () => watch.disconnect();
  }, [picked, onMark, problem]);

  return (
    <div ref={wrapRef} className="relative">
      <div
        ref={bodyRef}
        tabIndex={-1}
        data-landing
        onClick={onTextClick}
        style={style}
        className="text-slate-200 selection:bg-indigo-500 selection:text-white"
      >
        {paragraphs.length ? (
          <Paragraphs text={text} paragraphs={paragraphs} marks={marks} />
        ) : (
          <p className="text-slate-400">This chapter has no text.</p>
        )}
      </div>
      {picked && (
        <div
          ref={barRef}
          role="group"
          aria-label={onMark ? "Change this highlight" : "Highlight this passage"}
          onMouseDown={(e) => e.preventDefault()}
          className="absolute z-10 w-max max-w-full select-none rounded border border-slate-600 bg-slate-800 shadow-lg shadow-black/50"
        >
          <div className="flex items-center">
            {COLOURS.map(({ name, swatch }) => (
              <button
                key={name}
                type="button"
                title={`Highlight in ${name}`}
                aria-label={`Highlight in ${name}`}
                aria-pressed={onMark ? onMark.color === name : undefined}
                onClick={() => void save(name)}
                className="grid h-11 w-11 place-items-center rounded hover:bg-slate-700"
              >
                <span className={`h-5 w-5 rounded-full ${swatch} ${onMark?.color === name ? "ring-2 ring-white ring-offset-2 ring-offset-slate-800" : ""}`} />
              </button>
            ))}
            {onMark && (
              <button
                type="button"
                onClick={() => void act(() => onRemove(onMark), "Highlight removed.", "The highlight was not removed. Check your connection and try again.")}
                className="h-11 rounded px-3 text-sm text-slate-100 hover:bg-slate-700"
              >
                Remove
              </button>
            )}
          </div>
          <div role="alert">{problem && <p className="w-60 px-3 pb-2 text-xs text-rose-200">{problem}</p>}</div>
        </div>
      )}
      <p role="status" className="sr-only">
        {spoken}
      </p>
    </div>
  );
}
