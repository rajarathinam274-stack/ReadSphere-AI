interface NoticesProps {
  status: string | null;
  error: string | null;
  /** Spacing and text size of the boxes. */
  className?: string;
}

/**
 * Status and error messages that screen readers speak. The two regions stay on the page while
 * empty, because a region that arrives together with its message is often not read out.
 */
export function Notices({ status, error, className = "mb-4 px-4 py-2 text-sm" }: NoticesProps) {
  return (
    <div className="!my-0">
      <div role="status">
        {status && (
          <div className={`rounded border border-emerald-700 bg-emerald-950/60 text-emerald-200 ${className}`}>{status}</div>
        )}
      </div>
      <div role="alert">
        {error && <div className={`rounded border border-rose-700 bg-rose-950/60 text-rose-200 ${className}`}>{error}</div>}
      </div>
    </div>
  );
}
