"""Reproducible M4 NLP Baseline Evaluation Script.

Executes TF-IDF + LogisticRegression, TF-IDF + LinearSVC, curated vocabulary matching,
and hybrid concept extraction benchmarks on the work-split evaluation corpus
(`m4-domain-benchmark-v1`) and writes a measured Markdown report.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.concept_extraction import evaluate_concept_extraction  # noqa: E402
from app.services.nlp_classification import evaluate_classifiers  # noqa: E402
from app.services.nlp_eval_dataset import (  # noqa: E402
    CLASSIFICATION_SAMPLES,
    CONCEPT_EVAL_SAMPLES,
    DATASET_VERSION,
)


def main() -> None:
    clf_results = evaluate_classifiers(seed=42)
    concept_results = evaluate_concept_extraction()

    report_path = REPO_ROOT / "docs" / "evaluations" / "M4_NLP_BASELINE_REPORT.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    eval_date = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")

    lines = [
        "# ReadSphere AI — Milestone 4 NLP Baseline Evaluation Report",
        "",
        f"> **Evaluation Date:** {eval_date}  ",
        (
            f"> **Dataset Version:** `{DATASET_VERSION}` "
            "(project-owned synthetic/curated domain corpus)  "
        ),
        (
            f"> **Classification Corpus:** {len(CLASSIFICATION_SAMPLES)} passages "
            "across 32 works / 8 taxonomy categories  "
        ),
        f"> **Concept Gold Corpus:** {len(CONCEPT_EVAL_SAMPLES)} annotated passages  ",
        (
            "> **Leakage Control:** Strict `StratifiedGroupKFold` by `work_id` "
            "(`n_splits=4`, zero work overlap)"
        ),
        "",
        "---",
        "",
        "## 1. Subject Classification Baselines (`TF-IDF` + Linear Classifiers)",
        "",
        (
            "| Model | Version | Train / Test Works | Train / Test Samples | "
            "Accuracy | Macro F1 | Micro F1 |"
        ),
        "|---|---|---|---|---|---|---|",
    ]
    for item in clf_results:
        cfg = item.config
        m = item.metrics
        lines.append(
            f"| `{item.model_name}` | `{item.model_version}` | "
            f"{cfg['train_works']} / {cfg['test_works']} | "
            f"{cfg['train_samples']} / {cfg['test_samples']} | "
            f"{m['accuracy']:.4f} | {m['macro_f1']:.4f} | {m['micro_f1']:.4f} |"
        )

    lines.extend(["", "### Per-Class Metrics (`tfidf_logistic_regression`)", ""])
    lines.append("| Category | Precision | Recall | F1 | Support |")
    lines.append("|---|---|---|---|---|")
    for label, row in clf_results[0].metrics["per_class"].items():
        lines.append(
            f"| `{label}` | {row['precision']:.4f} | {row['recall']:.4f} | "
            f"{row['f1']:.4f} | {row['support']} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 2. Concept Extraction Baselines",
            "",
            (
                "| Extractor | Version | Samples | TP | FP | FN | "
                "Micro Precision | Micro Recall | Micro F1 | Macro F1 |"
            ),
            "|---|---|---|---|---|---|---|---|---|---|",
        ]
    )
    for item in concept_results:
        m = item.metrics
        lines.append(
            f"| `{item.model_name}` | `{item.model_version}` | {m['samples']} | "
            f"{m['true_positives']} | {m['false_positives']} | {m['false_negatives']} | "
            f"{m['micro_precision']:.4f} | {m['micro_recall']:.4f} | "
            f"{m['micro_f1']:.4f} | {m['macro_f1']:.4f} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 3. Observations & Documented Limitations",
            "",
            (
                "- All metrics above were measured directly by "
                "`backend/scripts/evaluate_nlp_baselines.py`."
            ),
            (
                "- `curated_vocab_matcher` achieves high precision against canonical domain "
                "concepts while `hybrid_vocab_np_baseline` trades precision for exploratory "
                "candidate discovery (`ai_suggested` status, requiring librarian review before "
                "becoming authoritative)."
            ),
            (
                "- Evaluation uses a controlled 32-work English domain benchmark "
                "(`m4-domain-benchmark-v1`); once real public-domain or open-licensed textbooks "
                "are ingested in production, re-run evaluations against held-out work splits and "
                "update `DATASET_CARD.md`."
            ),
            "",
        ]
    )

    report_path.write_text("\n".join(lines), encoding="utf-8")
    summary = {
        "classification": [
            {
                "model": r.model_name,
                "metrics": {
                    k: r.metrics[k] for k in ("accuracy", "macro_f1", "micro_f1")
                },
            }
            for r in clf_results
        ],
        "concept_extraction": [
            {"model": r.model_name, "metrics": r.metrics}
            for r in concept_results
        ],
        "report_path": str(report_path),
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
