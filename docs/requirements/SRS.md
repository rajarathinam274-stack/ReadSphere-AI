# ReadSphere AI — Software Requirements Specification (SRS)

> **Version:** 0.1.0 (Milestone 1 Baseline)  
> **Last Updated:** 2026-11-26  
> **Scope:** ReadSphere AI v1.0

---

## 1. Purpose & Product Overview

ReadSphere AI is an intelligent digital library and research platform designed for general readers, lifelong learners, researchers, librarians, and administrators. Its core differentiators are a **rights-aware Book Knowledge Graph** and a user-controlled, evidence-based **Personal Knowledge Twin**.

---

## 2. User Roles & Access Matrix

| Role | Code | Core Capabilities |
|---|---|---|
| Reader | `reader` | Browse/search authorized books, read PDF/EPUB, save bookmarks/highlights/notes, run single/multi-book RAG over permitted books, view/manage own Knowledge Twin & Learning Paths, export/delete own data. |
| Researcher | `researcher` | All Reader capabilities plus multi-book comparative synthesis, research sessions, and structured cited research summaries. |
| Librarian | `librarian` | Manage books, authors, editions, content-rights records, upload authorized files, review ingestion/extraction outputs, approve/restrict/unpublish content. |
| Administrator | `admin` | Full system governance: manage users/roles, inspect rights & audit logs, monitor ingestion/AI jobs, manage model versions and rollbacks. |

Authorization is enforced server-side on every endpoint and retrieval query; hiding UI controls is never treated as access control.

---

## 3. Functional Requirements & Status Matrix

Status legend: `Not Started` | `In Progress` | `Blocked` | `Implemented — Not Verified` | `Done`

### 3.1 Authentication, Profiles & Personal Data
- **FR-001** Register, authenticate, log out, and recover access securely. *(Partial — Done for register/login/logout via FastAPI integration tests; password recovery flow planned)*
- **FR-002** Support `reader`, `researcher`, `librarian`, and `admin` roles. *(Done — verified in RBAC unit & integration tests)*
- **FR-003** Backend enforces role and resource-level authorization. *(Done — verified in API integration tests)*
- **FR-004** Users can update basic profile and reading preferences. *(Implemented — Not Verified end-to-end via HTTP test; schema/route ready)*
- **FR-005** Users can view, export, and request deletion of personal reading/learning data. *(Partial — `/users/me/export` verified in integration tests; `/users/me` DELETE implemented, not yet HTTP-tested)*

### 3.2 Catalogue & Content Rights Management
- **FR-006** Store books, works, editions, authors, publishers, languages, subjects, identifiers, descriptions. *(Done — verified in API integration tests)*
- **FR-007** Support PDF and EPUB files in v1.0. *(Done — validated multipart upload, magic-byte check, PyPDF & EbookLib extraction verified in `test_ingestion_m3.py`)*
- **FR-008** Store explicit rights/licensing record for every ingested full-text file. *(Done — verified in API integration tests & rights policy unit tests)*
- **FR-009** Separate bibliographic metadata permissions from full-text storage, processing, display, and redistribution permissions. *(Done — verified in unit & API integration tests)*
- **FR-010** Support upload, validation, processing, approval, restriction, unpublishing, and removal workflows. *(Done — `/editions/{id}/upload`, `/files/{id}/approval`, `DELETE /files/{id}`, and ingestion job retry/tracking verified in `test_ingestion_m3.py`)*
- **FR-011** Maintain edition-specific identifiers and metadata. *(Done — verified in API integration tests)*
- **FR-012** Display only books and files the current user is allowed to access. *(Done — verified in API integration tests)*

### 3.3 Reader & Reading Activity (FR-013 – FR-018)
- **FR-013** Open authorized PDF/EPUB in web app. *(Done — chapter-based reader with rights/publication-status enforcement, ReaderView UI; raw PDF/EPUB rendering deferred to M3 file ingestion)*
- **FR-014** Save reading location and progress per user and edition. *(Done — `PUT /reading-progress/{edition_id}` upsert + `GET /reading-progress` listing; verified in `test_reader_m2.py`)*
- **FR-015** Bookmarks, highlights, and personal notes. *(Done — CRUD endpoints for bookmarks, color-coded highlights, notes; frontend integration verified)*
- **FR-016** Private notes and reading history private by default. *(Done — ownership enforcement on every annotation endpoint + privacy unit test; `visibility` defaults to `private`)*
- **FR-017** Search within a book. *(Done — `GET /editions/{edition_id}/search?q=` lexical search with snippet context; verified in `test_reader_m2.py`)*
- **FR-018** Clear states when a book is unavailable or access ended. *(Done — `access_expires_at` time-based expiry blocks display but preserves metadata; verified in `test_expired_edition_blocks_display_but_keeps_metadata`)*

### 3.4 Ingestion & NLP (FR-019 – FR-026)
- **FR-019 – FR-022** File/rights validation, private filesystem object storage, PDF (`pypdf`) & EPUB (`ebooklib`+`bs4`) extraction, selective OCR flagging (`needs_ocr`), chapter-aware chunking, checksum deduplication & idempotent job retries. *(Done — Milestone 3 verified in `test_ingestion_m3.py`; optional Celery/Redis queue event dispatch included)*
- **FR-023 – FR-026** Subject taxonomy, TF-IDF + LogReg/LinearSVM classification baseline, curated concept vocabulary + linguistic noun-phrase/spaCy extraction with provenance & human review workflow, evaluation scripts & benchmark report (`M4_NLP_BASELINE_REPORT.md`). *(Done — Milestone 4 verified in `test_nlp_m4.py`)*

### 3.5 Semantic Search & Cited RAG (FR-027 – FR-036)
- **FR-027 – FR-036** Lexical metadata filters, dense pgvector passage search, hybrid fusion, access-filtered retrieval, single/multi-book RAG, Cross-Encoder reranking, verifiable citations, citation validation, abstention on weak evidence, prompt-injection isolation. *(Not Started — Milestones 5–6)*

### 3.6 Summaries & Learning Tools (FR-037 – FR-042)
- **FR-037 – FR-042** Brief/standard/detailed book & chapter summaries, key concepts, source-grounded flashcards and quizzes, editable user artifacts. *(Not Started — Milestone 6)*

### 3.7 Book Knowledge Graph (FR-043 – FR-049)
- **FR-043 – FR-049** Neo4j nodes/edges with provenance, human-reviewed vs AI-suggested distinction, visual explorer, passage navigation, graph-assisted discovery. *(Not Started — Milestone 8)*

### 3.8 Personal Knowledge Twin (FR-050 – FR-056)
- **FR-050 – FR-056** User-specific inspectable profile, learning events, evidence-based concept states (`Discovered`, `Exploring`, `Studying`, `Practised`, `Demonstrated`, `Needs Revision`), assessment-grounded estimates, explanations, user edit/export/reset/delete. *(Not Started — Milestone 9)*

### 3.9 Recommendations & Learning Paths (FR-057 – FR-063)
- **FR-057 – FR-063** Content-based, cold-start onboarding, collaborative filtering, graph-augmented hybrid ranking, explainable reasons, user-editable learning paths. *(Not Started — Milestones 7 & 9)*

### 3.10 Research Assistant & Agents (FR-064 – FR-071)
- **FR-064 – FR-071** LangGraph deterministic/bounded research workflow, allow-listed access-filtered tools, cross-book comparisons, session persistence, audit logging. *(Not Started — Milestone 10)*

### 3.11 Administration & Operations (FR-072 – FR-078)
- **FR-072 – FR-078** User/role management, rights management, job monitoring, MLflow model registry/rollback, operational metrics, audit logs. *(Partial audit logging in Milestone 1; full dashboard in Milestones 11–12)*

---

## 4. Non-Functional Requirements Targets (Unmeasured Baseline)

All latency/accessibility targets (`NFR-001` – `NFR-017`) are engineering targets to be benchmarked once each corresponding subsystem is built:
- **NFR-001:** Metadata search p95 ≤ 500 ms (reference load TBD).
- **NFR-002:** Semantic retrieval p95 ≤ 3 s excluding LLM generation (reference corpus TBD).
- **NFR-005:** Passwords hashed with established cryptographic KDF (PBKDF2-HMAC-SHA256 / Argon2id).
- **NFR-007 / NFR-015:** Private-by-default learner data; strict rights verification prior to full-text ingestion or display.
- **NFR-012:** Target WCAG 2.2 AA accessibility for primary user journeys.
- **NFR-013:** Reproducible local stack via Docker Compose.
