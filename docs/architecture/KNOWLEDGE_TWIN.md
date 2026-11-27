# ReadSphere AI — Personal Knowledge Twin Design

> **Status:** Planned (Target Implementation: Week 10 / Milestone 9)  
> **Privacy Default:** Strictly private to the owning user (`NFR-007`)

---

## 1. Purpose & Ethical Guardrails

The **Personal Knowledge Twin** is an inspectable, user-owned learner-state model linked to canonical concepts in the Book Knowledge Graph.

Non-negotiable design rules:
1. **Not an opaque psychological profile:** Never infer personality traits, sensitive demographics, or general intelligence.
2. **Evidence-based mastery:** Reading time, page opens, or clicks alone **must never** advance a concept to `Practised` or `Demonstrated`. Mastery evidence requires quiz/assessment performance, spaced-revision checks, or explicit user confirmation.
3. **Full user sovereignty:** Users can inspect every concept state and its supporting evidence, manually correct states, export all Twin data as JSON, reset their Twin, or permanently delete it (`FR-005`, `FR-056`).

---

## 2. Learner Concept States

| State | Triggering Evidence |
|---|---|
| `Discovered` | Concept encountered via search, graph browsing, or book metadata. |
| `Exploring` | Reader opens chapters covering the concept or saves initial bookmarks/highlights. |
| `Studying` | Reader completes chapter readings, saves notes, or reviews flashcards. |
| `Practised` | Reader completes at least one practice quiz/exercise on the concept. |
| `Demonstrated` | Reader meets calibrated assessment threshold across questions/delayed revision. |
| `Needs Revision` | Scheduled/delayed revision check missed, quiz regression observed, or flagged by user. |

---

## 3. Data Entities (Planned)

- `concepts`: Canonical concept registry linked to Knowledge Graph `Concept` nodes.
- `learner_concepts`: `(user_id, concept_id, state, numeric_estimate, uncertainty, evidence_summary, updated_at)`.
- `learning_events`: Immutable log of `(user_id, concept_id, event_type, evidence_ref, timestamp)`.
- `assessments` & `assessment_attempts`: Source-chunk-grounded quizzes used to calibrate mastery estimates.
- `learning_paths` & `learning_path_items`: User-editable ordered steps connecting goals, concepts, and authorized chapters.

---

## 4. Explainability Contract

Every state transition or learning-path recommendation returned by the API must include a human-readable `rationale` referencing the exact learning event IDs, quiz scores, or prerequisite concepts that caused it.
