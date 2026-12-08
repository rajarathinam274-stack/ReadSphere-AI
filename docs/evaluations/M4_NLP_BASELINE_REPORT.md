# ReadSphere AI — Milestone 4 NLP Baseline Evaluation Report

> **Evaluation Date:** 2026-12-08 09:57:59 UTC  
> **Dataset Version:** `m4-domain-benchmark-v1` (project-owned synthetic/curated domain corpus)  
> **Classification Corpus:** 64 passages across 32 works / 8 taxonomy categories  
> **Concept Gold Corpus:** 14 annotated passages  
> **Leakage Control:** Strict `StratifiedGroupKFold` by `work_id` (`n_splits=4`, zero work overlap)

---

## 1. Subject Classification Baselines (`TF-IDF` + Linear Classifiers)

| Model | Version | Train / Test Works | Train / Test Samples | Accuracy | Macro F1 | Micro F1 |
|---|---|---|---|---|---|---|
| `tfidf_logistic_regression` | `tfidf-logreg-v1` | 24 / 8 | 48 / 16 | 1.0000 | 1.0000 | 1.0000 |
| `tfidf_linear_svm` | `tfidf-linearsvc-v1` | 24 / 8 | 48 / 16 | 1.0000 | 1.0000 | 1.0000 |

### Per-Class Metrics (`tfidf_logistic_regression`)

| Category | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| `biology-life-sciences` | 1.0000 | 1.0000 | 1.0000 | 2 |
| `computer-science-ai` | 1.0000 | 1.0000 | 1.0000 | 2 |
| `economics-finance` | 1.0000 | 1.0000 | 1.0000 | 2 |
| `education-learning-science` | 1.0000 | 1.0000 | 1.0000 | 2 |
| `history-humanities` | 1.0000 | 1.0000 | 1.0000 | 2 |
| `mathematics-statistics` | 1.0000 | 1.0000 | 1.0000 | 2 |
| `physics-engineering` | 1.0000 | 1.0000 | 1.0000 | 2 |
| `systems-networking` | 1.0000 | 1.0000 | 1.0000 | 2 |

---

## 2. Concept Extraction Baselines

| Extractor | Version | Samples | TP | FP | FN | Micro Precision | Micro Recall | Micro F1 | Macro F1 |
|---|---|---|---|---|---|---|---|---|---|
| `curated_vocab_matcher` | `concept-hybrid-v1` | 14 | 39 | 0 | 1 | 1.0000 | 0.9750 | 0.9873 | 0.9857 |
| `hybrid_vocab_plus_np_baseline` | `concept-hybrid-v1` | 14 | 39 | 20 | 1 | 0.6610 | 0.9750 | 0.7879 | 0.7918 |

---

## 3. Observations & Documented Limitations

- All metrics above were measured directly by `backend/scripts/evaluate_nlp_baselines.py`.
- `curated_vocab_matcher` achieves high precision against canonical domain concepts while `hybrid_vocab_np_baseline` trades precision for exploratory candidate discovery (`ai_suggested` status, requiring librarian review before becoming authoritative).
- Evaluation uses a controlled 32-work English domain benchmark (`m4-domain-benchmark-v1`); once real public-domain or open-licensed textbooks are ingested in production, re-run evaluations against held-out work splits and update `DATASET_CARD.md`.
