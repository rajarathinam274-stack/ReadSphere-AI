# ReadSphere AI — Project Audit & Gap Analysis

> **Audit Date:** 2026-11-26  
> **Auditor:** Lead AI Development Agent  
> **Workspace Path:** `C:\Users\Admin\.gemini\antigravity\scratch\ReadSphere-AI`  
> **Repository Status:** Greenfield initialization (directory `C:\Users\Admin\.gemini\antigravity\scratch` was empty prior to initialization)

---

## 1. Repository & Environment Audit

### 1.1 Existing Codebase
- **Files found before initialization:** None (`scratch` directory was empty; no active workspace was attached).
- **Existing frontend stack:** None.
- **Existing backend stack:** None.
- **Existing database/migrations:** None.
- **Existing tests/CI:** None.
- **Git status:** Not initialized (`git` CLI was not found on the local system PATH).

### 1.2 Local Toolchain Inspection
Observed on the host environment during audit:
- **Python:** `Python 3.14.6` (`C:\Users\Admin\AppData\Local\Programs\Python\Python314\python.exe`) with `sqlite3 3.50.4`, `venv`, and `ensurepip` (`pip 26.1.2`).
- **Git:** Not found on PATH or `C:\Program Files\Git\cmd\git.exe`.
- **Node.js / npm:** Not found on PATH or `C:\Program Files\nodejs\node.exe`.
- **Docker:** Not found on PATH or `C:\Program Files\Docker\Docker\resources\bin\docker.exe`.
- **Network:** Sandboxed execution restricts outbound network access by default; external PyPI/npm package installation and Docker image pulls require local connectivity or user-approved execution outside the sandbox.

---

## 2. Gap Analysis Against ReadSphere AI v1.0 Requirements

Because the project starts from an empty directory, all 18 v1.0 scope items and 78 functional requirements (`FR-001` through `FR-078`) begin at **Not Started** prior to Milestone 1.

| Area | Requirement IDs | Baseline Status | Gap Summary |
|---|---|---|---|
| Auth, RBAC, Profiles & Privacy Export/Delete | FR-001 – FR-005 | Not Started (Targeted in Milestone 1) | User registration, login, PBKDF2/Argon2 password hashing, JWT/session handling, 4-role RBAC (`reader`, `researcher`, `librarian`, `admin`), profile updates, data export/deletion. |
| Catalogue, Editions & Content Rights | FR-006 – FR-012 | Not Started (Targeted in Milestone 1) | Normalized `books`, `editions`, `authors`, `book_authors`, `content_rights`, `audit_logs` tables, CRUD endpoints, rights separation (metadata vs full text). |
| Digital Reader & Reading Activity | FR-013 – FR-018 | Not Started | PDF/EPUB viewer, reading progress persistence, bookmarks, highlights, private notes, in-book search. |
| Rights-Aware Ingestion & NLP | FR-019 – FR-026 | Not Started | File validation, private object storage, PyMuPDF/EbookLib extraction, selective OCR, chapter-aware chunking, idempotency, Celery workers. |
| Semantic Search & Cited RAG | FR-027 – FR-036 | Not Started | PostgreSQL FTS + pgvector hybrid search, Cross-Encoder reranking, rights-filtered retrieval, citation validation, abstention, prompt-injection hardening. |
| Summaries & Learning Tools | FR-037 – FR-042 | Not Started | Extractive baseline + LLM chapter/book summaries, concepts, grounded flashcards & quizzes. |
| Book Knowledge Graph | FR-043 – FR-049 | Not Started | Neo4j schema, provenance-tracked relationships, visual graph explorer, navigation to supporting passages. |
| Personal Knowledge Twin | FR-050 – FR-056 | Not Started | Evidence-based learner concept states, assessment-backed mastery estimates, user inspect/correct/export/reset/delete controls. |
| Recommendations & Learning Paths | FR-057 – FR-063 | Not Started | Cold-start onboarding, content-based & hybrid recommenders, explainable rationales, editable learning paths. |
| Controlled Research Assistant | FR-064 – FR-071 | Not Started | LangGraph bounded workflow, allow-listed read-only/authorized tools, cross-book comparison, tool audit logging. |
| Admin, Operations & MLOps | FR-072 – FR-078 | Not Started | Job monitoring, model registry (MLflow), data pipelines (DVC), Prometheus/health metrics, rollback, CI workflows. |

---

## 3. Risks, Architecture Mismatches & Blockers

1. **Toolchain Availability (Local Blocker for Docker/Frontend/Git):** `git`, `node`/`npm`, and `docker` are not currently installed on this Windows host. Python 3.14.6 stdlib + SQLite are available locally.
   - *Mitigation:* Build standard production configurations (`docker-compose.yml`, FastAPI + SQLAlchemy + Alembic, React + TypeScript + Vite, GitHub Actions CI) AND keep the backend core testable with zero external network dependencies via Python stdlib unit/API tests where needed, while documenting exact commands to install third-party dependencies (`pip`, `npm`, `docker compose`) once toolchain/network access is available.
2. **Python 3.14 Compatibility:** Some ML/NLP packages (e.g., older PyTorch/spaCy/LightFM wheels) may lag Python 3.14 binary wheels on Windows.
   - *Mitigation:* Pin Docker runtime images to `python:3.12-slim` for guaranteed wheel compatibility across FastAPI, PyMuPDF, Sentence Transformers, LangGraph, and MLflow, while ensuring core backend Python code also runs cleanly on Python 3.12–3.14.
3. **Content Rights Compliance Risk:** Public catalogues (e.g., Open Library) or US public-domain lists (Project Gutenberg) do not automatically grant full-text storage/display/AI rights in all jurisdictions (e.g., India).
   - *Mitigation:* Enforce `content_rights` records as a foreign-key prerequisite on every full-text `book_file`, separating metadata permissions from full-text storage, processing, external LLM transmission, display, and redistribution.
4. **LLM API Key Dependency:** Hosted LLM providers require API keys and incur cost.
   - *Mitigation:* Provide a clean provider abstraction with deterministic test/local mock-free extractive/rule-based baselines and local-compatible configuration in `.env.example`.

---

## 4. Recommended Next Milestone

**Milestone 1 (Weeks 1–2 Foundation):**
1. Establish project configuration, `.env.example`, `.gitignore`, `LICENSE`, `README.md`, and `docker-compose.yml`.
2. Write foundational SRS, Architecture, Knowledge Graph, Knowledge Twin, Dataset Card, Content Rights, and Implementation Plan documents.
3. Implement Backend Foundation: FastAPI application, SQLAlchemy models + Alembic initial migration (`users`, `books`, `editions`, `authors`, `book_authors`, `content_rights`, `audit_logs`), secure authentication (`register`, `login`, `logout`, `users/me`, export/delete), RBAC (`reader`, `researcher`, `librarian`, `admin`), and Book/Edition/Rights CRUD endpoints with full authorization checks.
4. Scaffold React + TypeScript + Vite + Tailwind frontend connected to the `/api/v1` auth and catalogue APIs.
5. Implement and run automated tests (auth, RBAC, book/rights CRUD, validation, error handling) and verify them directly.
