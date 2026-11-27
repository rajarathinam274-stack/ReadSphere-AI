# ReadSphere AI — Dataset Card & Governance

> **Status:** Registry initialized; no external bulk datasets downloaded yet.  
> **Rule:** Record actual counts, checksums, and verified licences only after acquisition.

---

## 1. Candidate Sources & Intended Use

| Source | Intended Role | Governance / Rights Rules | Current Local Count |
|---|---|---|---|
| **Open Library** | Bibliographic metadata (`books`, `editions`, `authors`, ISBNs, subjects) | Use documented APIs / bulk dumps per Open Library guidance. Metadata access does **not** grant full-text storage or display rights. | 0 |
| **Project Gutenberg** | Candidate public-domain full-text corpus | Verify public-domain status in the target jurisdiction (e.g., India vs. US) per work before ingestion. Follow automated-access rules. | 0 |
| **OpenStax** | Educational textbooks (CC BY / CC BY-NC-SA) | Verify exact licence per title; preserve attribution and ShareAlike/NonCommercial constraints. | 0 |
| **Goodbooks-10k / Book-Crossing** | Offline recommendation benchmark research | Keep strictly separate from production user-consented interaction data; strip unnecessary demographic attributes. | 0 |
| **Qasper** | Long-document scientific QA method prototyping | Research papers only; never report Qasper results as book-domain RAG validation. | 0 |

---

## 2. Project-Owned Evaluation Targets (Proposed, Not Yet Collected)

All targets below are planning goals from Section 10.2 of the project specification. Current measured counts are **0**.

- Book metadata records: target 500 (actual: 0)
- Rights-verified full-text books: target 50–100 (actual: 0)
- Chapter records: target 500 (actual: 0)
- Manually reviewed concept annotations: target 500 (actual: 0)
- RAG question/passage/reference examples: target 300 (actual: 0)
- Human-reviewed chapter summaries: target 150 (actual: 0)
- Synthetic reader profiles: target 200 (actual: 0)
- Synthetic interaction events: target 5,000 (actual: 0)
- Graph relationship annotations: target 2,000 (actual: 0)
- Learning-path scenarios: target 100 (actual: 0)

---

## 3. Splitting & Leakage Controls

- Split retrieval, classification, and QA datasets by **work/book ID**, grouping related editions in the same split so near-duplicate passages never span train and test sets.
- Use temporal splits for recommendation datasets when timestamps are present.
- Maintain immutable held-out evaluation splits tracked via DVC once finalized.
