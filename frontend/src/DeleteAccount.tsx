import { type FormEvent, useState } from "react";
import { api, ApiError } from "./api";
import { Dialog } from "./Dialog";

const WORD = "delete";

interface DeleteAccountProps {
  token: string;
  /** Staff have added things to the catalogue, and those stay. */
  isStaff: boolean;
  onDeleted: () => void;
}

export function DeleteAccount({ token, isStaff, onDeleted }: DeleteAccountProps) {
  const [asking, setAsking] = useState(false);
  const [typed, setTyped] = useState("");
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function close() {
    if (busy) return;
    setAsking(false);
    setTyped("");
    setProblem(null);
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    if (typed.trim().toLowerCase() !== WORD) {
      setProblem(`Type the word “${WORD}” to confirm.`);
      return;
    }
    setBusy(true);
    setProblem(null);
    try {
      await api.deleteMe(token);
      onDeleted();
    } catch (err) {
      setProblem(err instanceof ApiError ? err.message : "Your account was not deleted. Check your connection and try again.");
      setBusy(false);
    }
  }

  return (
    <section className="mt-8 border-t border-line pt-6">
      <h2 className="font-semibold">Delete my account</h2>
      <p className="mt-2 text-sm text-soft">
        This removes your profile, reading history, bookmarks, highlights and notes for good. Export your data first if you want
        to keep a copy.
      </p>
      <button
        type="button"
        onClick={() => setAsking(true)}
        className="mt-4 min-h-11 rounded border border-bad-line px-4 text-sm text-bad hover:bg-bad-wash"
      >
        Delete my account
      </button>
      {asking && (
        <Dialog title="Delete your account?" onCancel={close}>
          <p className="mt-2 text-sm text-soft">
            Your profile, reading history, bookmarks, highlights and notes will be removed now. This cannot be undone.
          </p>
          <p className="mt-2 text-sm text-soft">
            The library’s activity log keeps its past entries under your account number, without your name or email.
            {isStaff && " Books and rights records you added stay in the catalogue."}
          </p>
          <form onSubmit={submit} className="mt-4">
            <label htmlFor="confirm-delete" className="block text-sm text-soft">
              Type “{WORD}” to confirm
            </label>
            <input
              id="confirm-delete"
              autoComplete="off"
              autoCapitalize="none"
              value={typed}
              onChange={(e) => setTyped(e.target.value)}
              className="mt-1 min-h-11 w-full rounded border border-edge bg-panel px-3 text-sm"
            />
            <div role="alert">{problem && <p className="mt-2 text-sm text-bad">{problem}</p>}</div>
            <div className="mt-5 flex flex-wrap gap-3">
              <button type="submit" aria-disabled={busy} className="min-h-11 rounded bg-bad px-4 text-sm font-medium text-white hover:bg-bad-strong">
                {busy ? "Deleting…" : "Delete my account"}
              </button>
              <button type="button" onClick={close} className="min-h-11 rounded bg-sunken px-4 text-sm hover:bg-press">
                Keep my account
              </button>
            </div>
          </form>
        </Dialog>
      )}
    </section>
  );
}
