import { FormEvent, useCallback, useEffect, useState } from "react";
import { api, ApiError } from "./api";
import { Notices } from "./Notices";
import type { Book, ContentRights, EditionFile, IngestionJob } from "./types";

interface LibrarianIngestionPanelProps {
  token: string;
  books: Book[];
  onRefreshBooks: () => Promise<void>;
  onOpenReader: (editionId: string) => void;
}

export function LibrarianIngestionPanel({
  token,
  books,
  onRefreshBooks,
  onOpenReader
}: LibrarianIngestionPanelProps) {
  const [selectedBookId, setSelectedBookId] = useState<string>("");
  const [selectedEditionId, setSelectedEditionId] = useState<string>("");
  const [rightsList, setRightsList] = useState<ContentRights[]>([]);
  const [selectedRightsId, setSelectedRightsId] = useState<string>("");
  const [editionLabel, setEditionLabel] = useState<string>("Digital Edition");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [files, setFiles] = useState<EditionFile[]>([]);
  const [jobs, setJobs] = useState<IngestionJob[]>([]);
  const [uploading, setUploading] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const selectedBook = books.find((b) => b.id === selectedBookId) ?? books[0] ?? null;

  useEffect(() => {
    if (!selectedBookId && books[0]) {
      setSelectedBookId(books[0].id);
    }
  }, [books, selectedBookId]);

  useEffect(() => {
    if (selectedBook && selectedBook.editions.length > 0) {
      if (!selectedBook.editions.some((e) => e.id === selectedEditionId)) {
        setSelectedEditionId(selectedBook.editions[0].id);
      }
    } else {
      setSelectedEditionId("");
    }
  }, [selectedBook, selectedEditionId]);

  const loadRights = useCallback(async () => {
    try {
      const items = await api.listContentRights(token);
      setRightsList(items);
      const verified = items.find((r) => r.verification_status === "verified");
      if (verified && !selectedRightsId) {
        setSelectedRightsId(verified.id);
      }
    } catch {
      setRightsList([]);
    }
  }, [token, selectedRightsId]);

  useEffect(() => {
    void loadRights();
  }, [loadRights]);

  const loadEditionIngestion = useCallback(async () => {
    if (!selectedEditionId) {
      setFiles([]);
      setJobs([]);
      return;
    }
    try {
      const [fileList, jobList] = await Promise.all([
        api.listEditionFiles(token, selectedEditionId),
        api.listIngestionJobs(token, selectedEditionId)
      ]);
      setFiles(fileList);
      setJobs(jobList);
    } catch {
      setFiles([]);
      setJobs([]);
    }
  }, [token, selectedEditionId]);

  useEffect(() => {
    void loadEditionIngestion();
  }, [loadEditionIngestion]);

  async function handleAttachEdition() {
    if (!selectedBook || !selectedRightsId) {
      setErrorMsg("Select a verified content-rights record first.");
      return;
    }
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const edition = await api.createEdition(token, selectedBook.id, {
        rights_id: selectedRightsId,
        edition_label: editionLabel.trim() || "Digital Edition",
        format_type: "digital"
      });
      await onRefreshBooks();
      setSelectedEditionId(edition.id);
      setStatusMsg("Attached edition with selected rights record.");
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : "Could not attach edition.");
    }
  }

  async function handleUpload(e: FormEvent) {
    e.preventDefault();
    if (!selectedEditionId || !selectedFile) return;
    setUploading(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await api.uploadEditionFile(token, selectedEditionId, selectedFile, true);
      setSelectedFile(null);
      setStatusMsg(
        res.deduplicated
          ? `Duplicate checksum detected — reused existing file & job (${res.job.status}).`
          : `Ingested ${res.file.original_filename}: job ${res.job.status} (${String(
              res.job.stats.chapters_created ?? 0
            )} chapters, ${String(res.job.stats.chunks_created ?? 0)} chunks).`
      );
      await loadEditionIngestion();
      await onRefreshBooks();
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : "Upload & ingestion failed.");
    } finally {
      setUploading(false);
    }
  }

  async function handleApprovalChange(
    fileId: string,
    nextStatus: "approved" | "pending_review" | "restricted"
  ) {
    setErrorMsg(null);
    try {
      await api.updateFileApproval(token, fileId, nextStatus);
      await loadEditionIngestion();
      setStatusMsg(`Updated file approval status to '${nextStatus}'.`);
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : "Failed to update file status.");
    }
  }

  async function handleDeleteFile(fileId: string) {
    setErrorMsg(null);
    try {
      await api.deleteEditionFile(token, fileId);
      await loadEditionIngestion();
      setStatusMsg("Removed stored file and purged extracted chapters/chunks.");
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : "Failed to remove file.");
    }
  }

  async function handleRetryJob(jobId: string) {
    setErrorMsg(null);
    try {
      const updated = await api.retryIngestionJob(token, jobId);
      await loadEditionIngestion();
      setStatusMsg(`Retried job cleanly (attempt #${updated.attempts}): ${updated.status}.`);
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : "Retry failed.");
    }
  }

  return (
    <div className="rounded-lg border border-slate-800 bg-slate-900 p-6 space-y-5">
      <div>
        <h2 className="text-xl font-bold">PDF / EPUB Content Ingestion Pipeline</h2>
        <p className="text-xs text-slate-400">
          Validates rights & magic bytes, stores binaries privately, extracts chapters & chunks idempotently.
        </p>
      </div>

      <Notices status={statusMsg} error={errorMsg} className="mt-5 px-3 py-2 text-xs" />

      {books.length === 0 ? (
        <p className="text-sm text-slate-400">Create a book first to attach editions and upload files.</p>
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="target-book" className="block text-xs text-slate-400">Target Book</label>
              <select
                id="target-book"
                value={selectedBook?.id ?? ""}
                onChange={(e) => setSelectedBookId(e.target.value)}
                className="mt-1 w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
              >
                {books.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.title} ({b.publication_status})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="target-edition" className="block text-xs text-slate-400">Target Edition</label>
              <div className="mt-1 flex flex-wrap gap-2">
                <select
                  id="target-edition"
                  value={selectedEditionId}
                  onChange={(e) => setSelectedEditionId(e.target.value)}
                  className="flex-1 rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                >
                  {selectedBook?.editions.length ? (
                    selectedBook.editions.map((ed) => (
                      <option key={ed.id} value={ed.id}>
                        {ed.edition_label ?? "Edition"} ({ed.format_type})
                      </option>
                    ))
                  ) : (
                    <option value="">No editions yet</option>
                  )}
                </select>
              </div>
              <div className="mt-2 flex flex-wrap gap-2">
                <select
                  aria-label="Verified Rights Record"
                  value={selectedRightsId}
                  onChange={(e) => setSelectedRightsId(e.target.value)}
                  className="flex-1 rounded border border-slate-700 bg-slate-950 px-2 py-1.5 text-xs"
                >
                  <option value="">Select verified rights record...</option>
                  {rightsList.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.licence_name} ({r.jurisdiction}) — {r.verification_status}
                    </option>
                  ))}
                </select>
                <input
                  aria-label="Label for the new edition"
                  value={editionLabel}
                  onChange={(e) => setEditionLabel(e.target.value)}
                  placeholder="Edition label"
                  className="w-32 rounded border border-slate-700 bg-slate-950 px-2 py-1.5 text-xs"
                />
                <button
                  type="button"
                  disabled={!selectedRightsId}
                  onClick={() => void handleAttachEdition()}
                  className="shrink-0 rounded bg-slate-800 px-3 py-1.5 text-xs text-indigo-300 hover:bg-slate-700 disabled:opacity-50"
                >
                  + Attach Edition
                </button>
              </div>
            </div>
          </div>

          {selectedEditionId && (
            <form onSubmit={handleUpload} className="space-y-3 rounded border border-slate-800 bg-slate-950/70 p-4">
              <label htmlFor="edition-file" className="block text-xs font-medium text-slate-300">
                Upload PDF or EPUB File
              </label>
              <div className="flex flex-wrap items-center gap-3">
                <input
                  id="edition-file"
                  type="file"
                  accept=".pdf,.epub,application/pdf,application/epub+zip"
                  onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
                  className="text-xs text-slate-300 file:mr-3 file:rounded file:border-0 file:bg-slate-800 file:px-3 file:py-1.5 file:text-xs file:text-slate-200 hover:file:bg-slate-700"
                />
                <button
                  type="submit"
                  disabled={!selectedFile || uploading}
                  className="rounded bg-indigo-600 px-4 py-1.5 text-xs font-medium text-white hover:bg-indigo-500 disabled:opacity-50"
                >
                  {uploading ? "Ingesting..." : "Upload & Process"}
                </button>
                <button
                  type="button"
                  onClick={() => onOpenReader(selectedEditionId)}
                  className="rounded border border-emerald-700 px-3 py-1.5 text-xs text-emerald-300 hover:bg-emerald-950/40"
                >
                  Open in Reader
                </button>
              </div>
            </form>
          )}

          {files.length > 0 && (
            <div className="space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                Private Stored Files
              </h3>
              {files.map((f) => (
                <div
                  key={f.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-800 bg-slate-950 p-3 text-xs"
                >
                  <div>
                    <div className="font-medium text-slate-200">
                      {f.original_filename} ({f.file_format.toUpperCase()} • {f.byte_size} bytes)
                    </div>
                    <div className="text-slate-400">
                      SHA-256: {f.sha256_checksum.slice(0, 16)}... • approval:{" "}
                      <span className="text-slate-300">{f.approval_status}</span>
                      {f.needs_ocr ? " • ⚠ Selective OCR recommended" : ""}
                    </div>
                  </div>
                  <div className="flex gap-2">
                    <select
                      aria-label={`Approval status of ${f.original_filename}`}
                      value={f.approval_status}
                      onChange={(e) =>
                        void handleApprovalChange(
                          f.id,
                          e.target.value as "approved" | "pending_review" | "restricted"
                        )
                      }
                      className="rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs"
                    >
                      <option value="approved">approved</option>
                      <option value="pending_review">pending_review</option>
                      <option value="restricted">restricted</option>
                    </select>
                    <button
                      type="button"
                      onClick={() => void handleDeleteFile(f.id)}
                      aria-label={`Remove ${f.original_filename}`}
                      className="rounded border border-rose-800 px-2 py-1 text-rose-300 hover:bg-rose-950/60"
                    >
                      Remove
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}

          {jobs.length > 0 && (
            <div className="space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                Ingestion Jobs
              </h3>
              {jobs.map((job) => (
                <div
                  key={job.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-800 bg-slate-950 p-3 text-xs"
                >
                  <div>
                    <div className="font-medium text-slate-200">
                      Status: <span className="uppercase">{job.status}</span> (stage: {job.stage},
                      attempts: {job.attempts})
                    </div>
                    <div className="text-slate-400">
                      Chapters: {String(job.stats.chapters_created ?? 0)} • Chunks:{" "}
                      {String(job.stats.chunks_created ?? 0)}
                      {job.error_message ? ` • Error: ${job.error_message}` : ""}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => void handleRetryJob(job.id)}
                    className="rounded bg-slate-800 px-2.5 py-1 text-xs text-slate-200 hover:bg-slate-700"
                  >
                    Idempotent Re-run
                  </button>
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
