# ReadSphere AI

> **Intelligent Digital Library & Research Platform** — rights-aware book management, a real reader with
> annotations, an ingestion pipeline, NLP baselines, and (next) cited retrieval over a library you are
> actually allowed to serve.

**Status as of 2026-12-31** · Milestones **M1–M4 complete**, **M5 (semantic search) not started** ·
31/31 backend tests passing · frontend builds clean · Docker Compose defined, not verified in CI

---

## Verified status

Numbers below were measured in this repository, not planned. Every one is reproducible — see the
[verification log](docs/product/2026-12-31-status-gamestorm-frontend-review.md#appendix--verification-log-2026-12-31).

| Area | State |
|---|---|
| Backend tests | **31 passing** (`pytest -q`, ~10 s) |
| API surface | **50 endpoints** across 9 routers, **22 tables**, **4 Alembic migrations** |
| Frontend build | clean — 42 modules, **227 kB JS / 71 kB gzip**, 34 kB CSS / 8 kB gzip |
| Security & privacy | PBKDF2-HMAC-SHA256, HS256 JWT + revocation, 4-role RBAC, audit log, `X-Trace-Id`, data export + erasure |
| Rights enforcement | server-side on every full-text path; a verified `content_rights` row is a prerequisite for storage, display and processing |
| AI features (M5+) | **no code yet** — no `pgvector`, embeddings, reranker, Neo4j or RAG in `backend/app` |
| Known gaps | **43 open items** (4 already fixed: session expiry, account deletion, catalogue pagination, seed data) — prioritised in the [basics checklist](docs/product/2026-12-31-missing-basics-checklist.md) |

---

## Quick start

### Option A — Docker Compose (full stack)

```bash
cp .env.example .env          # then replace SECRET_KEY, NEO4J_PASSWORD, …
docker compose up --build
```

| Service | URL |
|---|---|
| Frontend (nginx) | http://localhost:5173 |
| API docs (Swagger) | http://localhost:8000/api/v1/docs |
| Health | http://localhost:8000/api/v1/health |
| Neo4j browser | http://localhost:7474 |

Services: `postgres` (pgvector), `redis`, `neo4j`, `backend`, `frontend` — each with a healthcheck.

### Option B — local Python + Node

```bash
# backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
python scripts/seed_demo.py            # optional: 6 sample books + 2 accounts
uvicorn app.main:app --reload --port 8000

# frontend (second terminal)
cd frontend
npm install
npm run dev                            # http://localhost:5173, proxies /api to :8000
```

### Demo accounts (after seeding)

| Account | Password | Role |
|---|---|---|
| `librarian@readsphere.app` | `ReadSphere123` | librarian — books, rights records, chapters, ingestion |
| `reader@readsphere.app` | `ReadSphere123` | reader — reading, highlights, bookmarks, notes |

`scripts/seed_demo.py` seeds **through the API**, so every demo book carries a verified rights record;
it is idempotent (`--force` to re-seed, `--base-url` to target a running server).

---

## What works today

### M1 — Foundation & rights-aware catalogue ✅
- FastAPI `/api/v1` with `X-Trace-Id` middleware, SQLAlchemy 2.x + Alembic
- Auth (`register` / `login` / `logout`), 4-role RBAC (`reader` · `researcher` · `librarian` · `admin`)
- Book / Edition / ContentRights CRUD with authorization on every route
- Profile, personal-data export (**JSON**) and account erasure (`DELETE /users/me`)
- Admin role management and audit-log endpoints

### M2 — Digital library & reader ✅
- `ReaderView` with chapter navigation, in-book search, saved progress
- Bookmarks, colour-coded highlights, private notes — with ownership enforcement
- Time-based access expiry in the rights policy
- "My Library" — a **bookshelf** with face-out covers, keyboard roving, and an animated page-turn reader (`frontend/src/library/`)

### M3 — Rights-aware ingestion ✅
- Private filesystem object storage with a path-traversal guard
- Magic-byte / MIME / SHA-256 validation, `pypdf` + `ebooklib` chapter extraction, selective OCR flagging
- Overlapping chapter-aware chunking, deduplication, idempotent job retry
- File approval states (`approved` / `pending_review` / `restricted`) and removal

### M4 — NLP baselines & evaluation ✅
- 8-domain subject taxonomy; TF-IDF + LogisticRegression and TF-IDF + LinearSVC baselines
- Curated 40-concept vocabulary, alias normalisation, noun-phrase candidate extraction with span provenance
- Rights-gated `/editions/{id}/analyze`, reviewable AI-suggested concepts, reproducible benchmark script
- Measured metrics in the [M4 NLP Baseline Report](docs/evaluations/M4_NLP_BASELINE_REPORT.md)

### Fixed recently
- Session expiry is now surfaced in one place instead of failing silently mid-annotation
- "Delete my account" is reachable from Profile, with a typed confirmation
- Discover pages through the whole catalogue instead of stopping at the first 20 books
- `scripts/seed_demo.py` means a fresh clone is no longer an empty library

---

## Not built yet

| Milestone | Scope | Status |
|---|---|---|
| **M5 Semantic search** | pgvector + PostgreSQL FTS hybrid retrieval, access filtering, Recall@k / MRR / NDCG | **next; no code yet** |
| M6 Cited RAG | reranking, citation validation, abstention, summaries | not started |
| M7 Recommendations | cold-start onboarding, content-based + collaborative, rationales | not started |
| M8 Knowledge graph | Neo4j sync, provenance-tracked relations, graph explorer | not started |
| M9 Knowledge Twin | evidence-backed concept states, review scheduling, user controls | not started |
| M10 Research assistant | bounded LangGraph workflow, allow-listed tools, tool audit log | not started |
| M11–M12 | MLflow/DVC, Prometheus metrics, hardening, a11y, v1.0 | not started |

Full detail and exit criteria: [IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md).

---

## Design

The UI is mid-decision: `My Library` is a warm paper-and-walnut **bookcase**, while Discover/Auth/Profile are
dark slate. [Three directions](docs/product/mockups/library-directions.html) — search-first, shelf-first,
study-first — are mocked side by side using the repo's own typefaces, with today's screen for comparison:

```bash
python3 -m http.server 4173     # repo root, then open /docs/product/mockups/library-directions.html
```

> The images in `docs/screenshots/` predate the My Library redesign and are being re-captured.

---

## Documentation

| Document | What it covers |
|---|---|
| [SRS](docs/requirements/SRS.md) | 78 functional requirements, FR-001…FR-078 |
| [Architecture](docs/architecture/ARCHITECTURE.md) | services, data flow, boundaries |
| [Knowledge Graph](docs/architecture/KNOWLEDGE_GRAPH.md) · [Knowledge Twin](docs/architecture/KNOWLEDGE_TWIN.md) | M8 / M9 designs |
| [Content Rights](docs/licensing/CONTENT_RIGHTS.md) | licence model, jurisdictions, evidence rules |
| [Dataset Card](docs/datasets/DATASET_CARD.md) · [M4 report](docs/evaluations/M4_NLP_BASELINE_REPORT.md) | data provenance and measured baselines |
| [Deployment](docs/DEPLOYMENT.md) | setup, librarian access, EPUB import limits |
| [Implementation plan](docs/IMPLEMENTATION_PLAN.md) · [Project audit](docs/PROJECT_AUDIT.md) | roadmap and original gap analysis |
| [Repo status & frontend review](docs/product/2026-12-31-status-gamestorm-frontend-review.md) | verified status, Gamestorming session, ~30 idea cards, frontend priorities |
| [Missing basics checklist](docs/product/2026-12-31-missing-basics-checklist.md) | 22 table-stakes gaps (password reset, covers, citations, backups, DPDP items) |

---

## Tech stack

**Backend** — Python 3.11+ · FastAPI · SQLAlchemy 2.x · Alembic · Pydantic v2 · scikit-learn · pypdf / ebooklib · PostgreSQL + pgvector · Redis · Neo4j
**Frontend** — React 18 · TypeScript 5 · Vite 5 · Tailwind CSS 3 · hand-written CSS modules and self-hosted OFL fonts (`Literata`, `Sorts Mill Goudy`, `League Gothic`) for the library metaphor
**Tooling** — pytest · Ruff (line length 100, `E,F,I,UP,B`) · GitHub Actions (Python 3.12, Node 20)

---

## Project layout

```
backend/
  app/
    api/v1/          auth, users, books, content_rights, reader, ingestion, nlp, admin, health
    core/            config, rate limiting
    models/          SQLAlchemy entities (22 tables)
    schemas/         Pydantic contracts
    security/        passwords, JWT, RBAC
    services/        storage, parsers, ingestion, epub, rights policy, NLP, taxonomy
  alembic/versions/  0001 … 0004
  scripts/           seed_demo.py, evaluate_nlp_baselines.py, promote_librarian.py
  tests/             31 tests
frontend/
  src/               App.tsx, api.ts, types.ts, ReaderView, panels
  src/library/       the bookcase: rack, spines, covers, page-turn, library.css
docs/                requirements, architecture, licensing, evaluations, product
infrastructure/      Dockerfiles, postgres init
```

---

## Working on it

```bash
cd backend && pytest -q          # 31 tests
cd backend && ruff check .       # configured; 24 known errors today (mostly migrations)
cd frontend && npm run build     # typecheck + production build
```

[CONTRIBUTING.md](CONTRIBUTING.md) covers branching and the engineering rules — the important one being that
**no full-text book file may exist without a verified `content_rights` record**, and that docs must not claim
more than the code does.

## Licence

[MIT](LICENSE) for the software. Book content is governed separately by its own `content_rights` record, not by
this licence.
