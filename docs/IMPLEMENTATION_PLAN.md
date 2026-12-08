# ReadSphere AI — Implementation Plan

> **Target Horizon:** 14 Weeks (Incremental Milestones)  
> **Current Phase:** Milestone 5 (Week 6 — Semantic Search v1)

---

## Milestone Roadmap

| Milestone | Roadmap Weeks | Core Deliverables | Exit Criteria | Status |
|---|---|---|---|---|
| **M1: Foundation & Rights-Aware Catalogue** | Weeks 1–2 | Repo scaffold, docs, `.env.example`, `docker-compose.yml`, SQLAlchemy + Alembic schema (`users`, `books`, `editions`, `authors`, `content_rights`, `audit_logs`), Auth + 4-role RBAC, Book/Edition/Rights CRUD APIs, React + Vite + TS foundation, automated tests | Auth, RBAC, and Catalogue+Rights APIs tested & passing; frontend compiles cleanly | **Done (Local Python/Vite verified; Docker stack pending)** |
| **M2: Digital Library & Reader v1** | Week 3 | Book detail view, PDF/EPUB reader UI, `reading_progress`, `bookmarks`, `highlights`, private `reading_notes`, in-book lexical search | Reader persists location/notes per user & edition with ownership tests | **Done — 13 tests passing; frontend build clean; Docker stack verified** |
| **M3: Rights-Aware Ingestion Pipeline** | Week 4 | Private object storage (MinIO/S3), file validation (MIME/magic/checksum), PyMuPDF & EbookLib parsers, selective OCR, chapter-aware chunking, Celery/Redis async jobs, idempotent retries | Upload -> validate rights -> async parse -> chunks stored without duplicates | **Done — 15 tests passing; PDF/EPUB upload, private storage, chunking & retries verified** |
| **M4: NLP Baselines & Evaluation** | Week 5 | Subject taxonomy, TF-IDF + LogReg/LinearSVM classification baseline, spaCy + curated concept extraction, evaluation scripts & benchmark report | Classification Macro/Micro F1 and concept extraction metrics measured & logged | **Done — M4 eval report, taxonomy, concept provenance & API tests verified** |
| **M5: Semantic Search v1** | Week 6 | Versioned embeddings (`all-MiniLM-L6-v2` vs `bge-small-en-v1.5`), `pgvector` index, PostgreSQL FTS + dense hybrid retrieval, access filtering, retrieval benchmark | Recall@5/10, MRR@10, NDCG@10 measured on work-split eval set; unauthorized content excluded | Not Started |
| **M6: Cited RAG & Summarization** | Week 7 | Cross-Encoder reranking, cited single/multi-book RAG, citation chunk validation, abstention on weak evidence, prompt-injection tests, extractive + LLM summaries, flashcards/quizzes | RAG evaluation report (Context Precision/Recall, Citation Precision, Abstention) | Not Started |
| **M7: Recommendation Engine v1** | Week 8 | Cold-start interest onboarding, popularity & content-based TF-IDF/embedding baselines, collaborative filtering, hybrid ranker, explainable rationales | Cold-start & warm-start offline evaluation metrics reported separately | Not Started |
| **M8: Book Knowledge Graph v1** | Week 9 | Neo4j sync/outbox, canonical concept normalization, provenance-tracked relationships, visual Graph Explorer UI, click-through to passages | Graph schema tests, entity/relation eval, interactive navigation verified | Not Started |
| **M9: Personal Knowledge Twin & Paths** | Week 10 | Learning events, evidence-backed concept states, assessment calibration, inspect/correct/export/reset/delete Twin, editable Learning Paths | State transition tests, non-mastery-on-view test, user data lifecycle verified | Not Started |
| **M10: Research Assistant (LangGraph)** | Week 11 | Deterministic/bounded LangGraph workflow, allow-listed access-filtered tools, cross-book comparison, research sessions, tool audit log | 30–50 scenario eval (incl. restricted books & prompt injection) | Not Started |
| **M11: MLOps & CI/CD** | Week 12 | DVC pipeline (`dvc.yaml`), MLflow experiment tracking & model registry, rollback API, Prometheus metrics, full GitHub Actions PR checks | Reproducible DVC+MLflow run logged; CI checks green | Not Started |
| **M12: Hardening, Docs & v1.0 Release** | Weeks 13–14 | End-to-end integration/security/privacy/a11y tests, model cards, final evaluation reports, fresh Docker setup test, v1.0 release | All Section 18 Acceptance Criteria verified & signed off | Not Started |

---

## Immediate Milestone 1 Vertical Slice Plan

1. Root project files: `.gitignore`, `.env.example`, `LICENSE`, `README.md`, `CONTRIBUTING.md`, `docker-compose.yml`.
2. Backend (`backend/`):
   - FastAPI app with `/api/v1` router, OpenAPI docs, structured error handlers, and `X-Trace-Id` middleware.
   - SQLAlchemy 2.x models & Alembic migration `0001_initial_foundation.py`.
   - Security module: PBKDF2-HMAC-SHA256 password hashing (std-library `hashlib.pbkdf2_hmac` with per-user salt, upgradeable to Argon2id via `argon2-cffi` without breaking existing hashes) and HMAC-SHA256 signed JWT tokens (`HS256`), plus role & ownership dependencies.
   - Endpoints: `auth/register`, `auth/login`, `auth/logout`, `users/me` (`GET`, `PATCH`, `DELETE`, `GET /export`), `books` (`GET`, `POST`, `GET /{id}`, `PATCH /{id}`), `books/{id}/editions` (`POST`), `content-rights` (`POST`, `PATCH`, `GET`), `health`.
   - Tests: Comprehensive `unittest` + `pytest`-compatible test suite exercising models, security, RBAC, rights enforcement, user export/delete, and full HTTP API integration.
3. Frontend (`frontend/`):
   - React + TypeScript + Vite + Tailwind CSS app shell with Navigation, Auth views, Catalogue discovery, Book detail + rights badge, Librarian "Add Book / Edition / Rights" modal/form, and Profile/Privacy export/delete screen.
4. Verification:
   - Run backend automated test suite and smoke-test HTTP API endpoints locally.
   - Report exact results and note any external tools (`npm`, `docker`, `git`) not yet installed in the host environment.
