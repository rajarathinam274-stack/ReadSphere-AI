import { type FormEvent, useCallback, useState } from "react";
import { flushSync } from "react-dom";
import { ApiError } from "../api";
import type { ReadingNote } from "../types";

const LONGEST = 8000; // characters the server accepts

const fieldId = (noteId: string) => `note-${noteId}`;
/** Give this id to a note's Edit button, so focus can go back to it. */
export const editButtonId = (noteId: string) => `edit-${noteId}`;

export type Drafts = Record<string, string>;

/** Notes being edited, by id. Focus follows into the box and back to the Edit button. */
export function useNoteDrafts(unfinished: Drafts = {}) {
  const [drafts, setDrafts] = useState(unfinished);

  const changeDraft = useCallback((id: string, text: string) => setDrafts((now) => ({ ...now, [id]: text })), []);

  const startDraft = useCallback(
    (note: ReadingNote) => {
      flushSync(() => changeDraft(note.id, note.content));
      const field = document.getElementById(fieldId(note.id)) as HTMLTextAreaElement | null;
      field?.focus();
      field?.setSelectionRange(field.value.length, field.value.length);
    },
    [changeDraft]
  );

  const endDraft = useCallback((id: string) => {
    flushSync(() => setDrafts(({ [id]: _done, ...rest }) => rest));
    document.getElementById(editButtonId(id))?.focus();
  }, []);

  return { drafts, startDraft, changeDraft, endDraft };
}

interface NoteEditorProps {
  note: ReadingNote;
  draft: string;
  onChange: (text: string) => void;
  onSave: (text: string) => Promise<void>;
  onClose: () => void;
}

export function NoteEditor({ note, draft, onChange, onSave, onClose }: NoteEditorProps) {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  async function save(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    const text = draft.trim();
    if (text === note.content) return onClose();
    const length = [...text].length;
    if (!length) return setProblem("A note needs some words. To remove it, cancel and choose Delete.");
    if (length > LONGEST) {
      return setProblem(`A note can have up to ${LONGEST.toLocaleString()} characters. This one has ${length.toLocaleString()}.`);
    }
    setBusy(true);
    setProblem(null);
    try {
      await onSave(text);
      onClose();
    } catch (err) {
      setProblem(err instanceof ApiError ? err.message : "The note was not saved. Check your connection and try again.");
      setBusy(false);
    }
  }

  return (
    <form onSubmit={save}>
      <textarea
        id={fieldId(note.id)}
        aria-label="Edit note"
        rows={5}
        readOnly={busy}
        value={draft}
        onChange={(e) => onChange(e.target.value)}
        className="block w-full rounded border border-slate-600 bg-slate-950 px-3 py-2 text-sm leading-relaxed text-slate-100"
      />
      <div role="alert">{problem && <p className="mt-2 text-sm text-rose-300">{problem}</p>}</div>
      <div className="mt-2 flex flex-wrap gap-2 text-sm">
        <button type="submit" aria-disabled={busy} className="min-h-11 rounded bg-indigo-600 px-4 text-white hover:bg-indigo-500">
          {busy ? "Saving…" : "Save note"}
        </button>
        <button
          type="button"
          onClick={() => !busy && onClose()}
          className="min-h-11 rounded bg-slate-800 px-4 text-slate-100 hover:bg-slate-700"
        >
          Cancel
        </button>
      </div>
    </form>
  );
}
