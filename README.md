# ReadSphere AI

> **Intelligent Digital Library & Research Platform** featuring rights-aware book management, cited RAG, a Book Knowledge Graph, and an evidence-based Personal Knowledge Twin.

**Current Status:** Milestone 5 (Semantic Search v1) — *M1–M4 complete; Docker stack running*

---

## Implemented Features

### Milestone 1 — Foundation & Rights-Aware Catalogue ✅
- **Documentation & Governance Baseline:** [Project Audit](docs/PROJECT_AUDIT.md) · [Implementation Plan](docs/IMPLEMENTATION_PLAN.md) · [SRS](docs/requirements/SRS.md) · [Architecture](docs/architecture/ARCHITECTURE.md) · [Knowledge Graph](docs/architecture/KNOWLEDGE_GRAPH.md) · [Knowledge Twin](docs/architecture/KNOWLEDGE_TWIN.md) · [Dataset Card](docs/datasets/DATASET_CARD.md) · [Content Rights](docs/licensing/CONTENT_RIGHTS.md)
- **Backend:** FastAPI `/api/v1` with `X-Trace-Id` middleware · SQLAlchemy 2.x + Alembic (`0001_initial_foundation`) · PBKDF2-HMAC-SHA256 + HS256 JWT + logout revocation + 4-role RBAC · Auth, User profile/export/delete, Catalogue/Edition/Rights CRUD, Admin role/audit APIs
- **Frontend:** React + TypeScript + Vite + Tailwind CSS shell (auth, catalogue search, rights badges, librarian tools, profile/export)
- **Infrastructure:** `.env.example`, Docker Compose (pgvector, Redis, Neo4j, backend, frontend), CI workflow

### Milestone 2 — Digital Library & Reader v1 ✅
- **Backend:** Alembic migration `0002_reader_and_annotations` adding `chapters`, `reading_progress`, `bookmarks`, `highlights`, `reading_notes` tables + `access_expires_at` on editions · Reader/chapter CRUD · In-book lexical search · Reading progress upsert · Bookmark/highlight/note CRUD with ownership enforcement · Time-based access expiry in rights policy · User data export extended with reading data
- **Frontend:** `ReaderView.tsx` with chapter navigation, in-book search, progress saving, bookmarks, color-coded highlights, private notes, attribution · "My Library" tab with reading progress · Librarian chapter creation flow
- **Tests:** 13 passing (Ruff + pytest) covering reader, annotations, search, expiry, privacy

### Milestone 3 — Rights-Aware Ingestion Pipeline ✅
- **Backend:** Alembic migration `0003_ingestion_pipeline` adding `edition_files`, `content_chunks`, and `ingestion_jobs` · Private filesystem object storage (`PrivateObjectStorage`) with path-traversal guard · Magic-byte/MIME/SHA-256 validation · `pypdf` & `ebooklib`/`beautifulsoup4` chapter extraction · Selective OCR flagging (`needs_ocr`) · Overlapping chapter-aware chunking · Deduplication & idempotent job retry · File approval (`approved`/`pending_review`/`restricted`) and full removal endpoints
- **Frontend:** `LibrarianIngestionPanel.tsx` for uploading `.pdf`/`.epub` files, creating verified editions, reviewing ingestion jobs/chunks, retrying idempotently, and managing file approvals/removal
- **Tests:** 15 passing (Ruff + pytest) covering validation, traversal guard, rights gating, PDF/EPUB parsing, deduplication, idempotent retries, and removal

### Milestone 4 — NLP Baselines & Evaluation ✅
- **Backend:** Alembic migration `0004_nlp_baselines` adding `categories`, `book_categories`, `concepts`, `edition_concepts`, and `nlp_evaluation_runs` · 8-domain subject taxonomy · `scikit-learn` TF-IDF + LogisticRegression and TF-IDF + LinearSVC baselines · Curated 40-concept vocabulary + alias normalization + linguistic noun-phrase/spaCy candidate extractor with span provenance & human-review preservation · Rights-gated `/editions/{id}/analyze`, `/editions/{id}/analysis`, `/edition-concepts/{id}`, and `/nlp/evaluate` APIs
- **Evaluation:** Reproducible work-split benchmark script (`backend/scripts/evaluate_nlp_baselines.py`) generating measured metrics in [M4 NLP Baseline Report](docs/evaluations/M4_NLP_BASELINE_REPORT.md)
- **Frontend:** `NlpInsightsPanel.tsx` in book details for viewing predicted categories, concept provenance, running analyses/benchmarks, and reviewing AI-suggested concepts

*Upcoming: M5 Semantic Search, M6 Cited RAG, M7 Recommendations, M8 Knowledge Graph, M9 Knowledge Twin, M10 Research Assistant, M11–12 MLOps & Hardening.*

---

## Local Setup

### Option A: Docker Compose (Recommended Full Stack)

1. Copy `.env.example` to `.env` and replace placeholder secrets (`SECRET_KEY`, `NEO4J_PASSWORD`, etc.):
   ```bash
   cp .env.example .env
   ```
2. Start the stack:
   ```bash
   docker compose up --build
   ```
3. Access:
   - Frontend: `http://localhost:5173`
   - Backend API Docs: `http://localhost:8000/api/v1/docs`
   - Health Check: `http://localhost:8000/api/v1/health`

### Option B: Local Python + Node Development

1. Backend:
   ```bash
   cd backend
   python -m venv .venv
   # Activate venv, then:
   pip install -r requirements.txt
   alembic upgrade head
   python scripts/seed_demo.py        # optional: 6 sample books + 2 demo accounts
   uvicorn app.main:app --reload --port 8000
   ```
   Demo accounts after seeding: `librarian@readsphere.app` and `reader@readsphere.app`, password `ReadSphere123`.
2. Run backend tests:
   ```bash
   cd backend
   pytest -v
   ```
   (Or without `pytest` installed, run zero-dependency core tests via `python -m unittest discover -s tests -v`.)
3. Frontend:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

## Deployment and EPUB

See [Deployment and EPUB imports](docs/DEPLOYMENT.md) for setup, librarian access, and import limitations.
