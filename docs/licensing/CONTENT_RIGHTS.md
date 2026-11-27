# ReadSphere AI — Content Rights & Licensing Policy

> **Status:** Active Policy (Enforced in Milestone 1 `content_rights` schema & API)

---

## 1. Core Principle

A catalogue record, ISBN, or public web URL **never** implies permission to download, store, process, summarize, display, send to an external LLM, or redistribute full text.

Every edition or full-text file in ReadSphere AI must have an explicit `content_rights` record distinguishing independent permissions:

| Permission Flag | Meaning |
|---|---|
| `allow_metadata` | Store and display bibliographic metadata (title, author, ISBN, description). |
| `allow_storage` | Store the full-text binary file in private object storage. |
| `allow_local_processing` | Extract text, chunk, embed locally, and extract candidate concepts. |
| `allow_external_llm` | Send retrieved excerpts to an external/hosted LLM provider for RAG or summarization. |
| `allow_derivatives` | Generate and store summaries, flashcards, quizzes, or study notes. |
| `allow_display` | Render full-text pages/sections inside the authenticated web reader. |
| `allow_redistribution` | Allow user download or external export of source files/text. |
| `allow_model_training` | Permit use in model fine-tuning (default `false`). |

---

## 2. Mandatory Provenance Fields

Each `content_rights` record tracks:
- `source_name` and `source_url`
- `copyright_owner`
- `licence_name` and `licence_version`
- `jurisdiction` (e.g., `IN`, `US`, `GLOBAL-CC`)
- `retrieved_at`
- `attribution_text`
- `evidence_notes`
- `verification_status` (`pending`, `verified`, `restricted`, `revoked`)
- `verified_by_user_id` and `verified_at`

---

## 3. Jurisdictional & Operational Rules

1. **No Automatic US-to-India Public Domain Assumption:** A work marked public domain in the United States is not automatically public domain in India or other jurisdictions. Both copyright term and project jurisdiction must be checked and documented in `jurisdiction` and `evidence_notes`.
2. **Unclear Rights = Metadata Only:** If full-text rights cannot be verified, store metadata and an external reference link only (`allow_storage = false`, `allow_display = false`).
3. **Revocation Support:** Changing `verification_status` to `restricted` or `revoked` must immediately block reader access, ingestion, and AI retrieval for the linked edition/files.
4. **Repository Hygiene:** No copyrighted or private full-text book files may ever be committed to Git.
