import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "./api";
import type { EditionNlpAnalysis, NlpEvaluationRun } from "./types";

interface NlpInsightsPanelProps {
  token: string | null;
  editionId: string;
  canAnalyze: boolean;
}

export function NlpInsightsPanel({ token, editionId, canAnalyze }: NlpInsightsPanelProps) {
  const [analysis, setAnalysis] = useState<EditionNlpAnalysis | null>(null);
  const [evaluations, setEvaluations] = useState<NlpEvaluationRun[]>([]);
  const [classifier, setClassifier] = useState<"logistic_regression" | "linear_svm">(
    "logistic_regression"
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadAnalysis = useCallback(async () => {
    if (!token || !editionId) return;
    try {
      const data = await api.getEditionNlpAnalysis(token, editionId);
      setAnalysis(data);
    } catch {
      setAnalysis(null);
    }
  }, [token, editionId]);

  useEffect(() => {
    void loadAnalysis();
  }, [loadAnalysis]);

  async function handleRunAnalysis() {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const data = await api.analyzeEditionNlp(token, editionId, classifier);
      setAnalysis(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "NLP analysis failed.");
    } finally {
      setLoading(false);
    }
  }

  async function handleReviewConcept(
    linkId: string,
    status: "human_reviewed" | "rejected"
  ) {
    if (!token) return;
    try {
      await api.reviewEditionConcept(token, linkId, status);
      await loadAnalysis();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update concept review.");
    }
  }

  async function handleRunBenchmarks() {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const runs = await api.runNlpEvaluations(token, 42);
      setEvaluations(runs);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Evaluation benchmark failed.");
    } finally {
      setLoading(false);
    }
  }

  if (!token) {
    return (
      <p className="mt-3 text-xs text-slate-400">
        Sign in to inspect extracted subjects and concepts for authorized editions.
      </p>
    );
  }

  return (
    <div className="mt-4 space-y-3 rounded border border-slate-800 bg-slate-950/70 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-indigo-300">
            M4 NLP Taxonomy & Concept Provenance
          </h3>
          <p className="text-xs text-slate-400">
            TF-IDF classification & normalized concepts with source span evidence.
          </p>
        </div>
        {canAnalyze && (
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Classifier model"
              value={classifier}
              onChange={(e) =>
                setClassifier(e.target.value as "logistic_regression" | "linear_svm")
              }
              className="rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs"
            >
              <option value="logistic_regression">TF-IDF + LogReg</option>
              <option value="linear_svm">TF-IDF + LinearSVC</option>
            </select>
            <button
              type="button"
              disabled={loading}
              onClick={() => void handleRunAnalysis()}
              className="rounded bg-indigo-600 px-3 py-1 text-xs font-medium text-white hover:bg-indigo-500 disabled:opacity-50"
            >
              {loading ? "Analyzing..." : "Analyze Edition"}
            </button>
            <button
              type="button"
              disabled={loading}
              onClick={() => void handleRunBenchmarks()}
              className="rounded bg-slate-800 px-3 py-1 text-xs text-slate-200 hover:bg-slate-700"
            >
              Run Benchmark
            </button>
          </div>
        )}
      </div>

      {error && (
        <div role="alert" className="rounded border border-rose-800 bg-rose-950/60 px-3 py-1.5 text-xs text-rose-200">
          {error}
        </div>
      )}

      {analysis && (
        <div className="space-y-3 text-xs">
          <div>
            <span className="font-semibold text-slate-300">Predicted Categories: </span>
            {analysis.categories.length === 0 ? (
              <span className="text-slate-400">None yet — run Analyze Edition.</span>
            ) : (
              <span className="inline-flex flex-wrap gap-1.5">
                {analysis.categories.map((cat) => (
                  <span
                    key={cat.id}
                    className="rounded bg-indigo-950 px-2 py-0.5 text-indigo-200 border border-indigo-800"
                  >
                    {cat.category_name} ({(cat.confidence * 100).toFixed(0)}% • {cat.validation_status})
                  </span>
                ))}
              </span>
            )}
          </div>

          <div>
            <div className="mb-1 font-semibold text-slate-300">
              Extracted Concepts ({analysis.concepts.length})
            </div>
            {analysis.concepts.length === 0 ? (
              <p className="text-slate-400">No concepts extracted yet.</p>
            ) : (
              <div role="group" aria-label="Extracted concepts" tabIndex={0} className="max-h-48 space-y-1.5 overflow-y-auto pr-1">
                {analysis.concepts.map((c) => (
                  <div
                    key={c.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-800 bg-slate-900/70 p-2"
                  >
                    <div>
                      <span className="font-medium text-slate-100">{c.canonical_name}</span>{" "}
                      <span className="text-slate-400">
                        ({c.extraction_method}, conf {c.confidence.toFixed(2)},{" "}
                        <span
                          className={
                            c.validation_status === "human_reviewed"
                              ? "text-emerald-400"
                              : c.validation_status === "rejected"
                                ? "text-rose-400"
                                : "text-amber-300"
                          }
                        >
                          {c.validation_status}
                        </span>
                        )
                      </span>
                      <div className="text-[11px] text-slate-400 italic">“{c.source_span}”</div>
                    </div>
                    {canAnalyze && (
                      <div className="flex gap-1">
                        <button
                          type="button"
                          onClick={() => void handleReviewConcept(c.id, "human_reviewed")}
                          aria-label={`Approve ${c.canonical_name}`}
                          className="rounded border border-emerald-800 px-2 py-0.5 text-[11px] text-emerald-300 hover:bg-emerald-950"
                        >
                          Approve
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleReviewConcept(c.id, "rejected")}
                          aria-label={`Reject ${c.canonical_name}`}
                          className="rounded border border-rose-800 px-2 py-0.5 text-[11px] text-rose-300 hover:bg-rose-950"
                        >
                          Reject
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {evaluations.length > 0 && (
        <div className="border-t border-slate-800 pt-2 text-xs">
          <div className="mb-1 font-semibold text-slate-300">Latest Benchmark Run Results</div>
          <div className="grid gap-2 sm:grid-cols-2">
            {evaluations.map((run) => (
              <div key={run.id} className="rounded border border-slate-800 bg-slate-900 p-2">
                <div className="font-medium text-slate-200">{run.model_name}</div>
                <div className="text-[11px] text-slate-400">
                  {run.task_type} • {run.dataset_version}
                </div>
                <div className="mt-1 text-[11px] text-emerald-300">
                  {run.task_type === "subject_classification"
                    ? `Acc: ${String(run.metrics.accuracy)} • Macro F1: ${String(
                        run.metrics.macro_f1
                      )} • Micro F1: ${String(run.metrics.micro_f1)}`
                    : `Precision: ${String(run.metrics.micro_precision)} • Recall: ${String(
                        run.metrics.micro_recall
                      )} • F1: ${String(run.metrics.micro_f1)}`}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
