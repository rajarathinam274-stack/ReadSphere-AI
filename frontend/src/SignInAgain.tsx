import { type FormEvent, useState } from "react";
import { api, ApiError } from "./api";
import { Dialog } from "./Dialog";

interface SignInAgainProps {
  email: string;
  /** The new token, or null when the reader would rather not sign in now. */
  onDone: (token: string | null) => void;
}

/** Shown when a session ends in the middle of something. The page behind it stays as it was. */
export function SignInAgain({ email, onDone }: SignInAgainProps) {
  const [password, setPassword] = useState("");
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setProblem(null);
    try {
      onDone((await api.login({ email, password })).access_token);
    } catch (err) {
      setProblem(err instanceof ApiError ? err.message : "Could not sign in. Check your connection and try again.");
      setBusy(false);
    }
  }

  return (
    <Dialog title="Your session has ended" onCancel={() => onDone(null)}>
      <p className="mt-2 text-sm text-slate-300">
        Enter your password to carry on from here. What you were doing will be finished for you.
      </p>
      <form onSubmit={submit} className="mt-4">
        <p className="break-words text-sm">
          Signing in as <strong className="font-semibold">{email}</strong>
        </p>
        <input type="email" autoComplete="username" value={email} readOnly hidden />
        <label htmlFor="again-password" className="mt-4 block text-sm text-slate-300">
          Password
        </label>
        <input
          id="again-password"
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="mt-1 min-h-11 w-full rounded border border-slate-700 bg-slate-950 px-3 text-sm"
        />
        <div role="alert">{problem && <p className="mt-2 text-sm text-rose-300">{problem}</p>}</div>
        <div className="mt-5 flex flex-wrap gap-3">
          <button type="submit" aria-disabled={busy} className="min-h-11 rounded bg-indigo-600 px-4 text-sm font-medium text-white hover:bg-indigo-500">
            {busy ? "Signing in…" : "Sign in and continue"}
          </button>
          <button type="button" onClick={() => onDone(null)} className="min-h-11 rounded bg-slate-800 px-4 text-sm hover:bg-slate-700">
            Not now
          </button>
        </div>
      </form>
    </Dialog>
  );
}
