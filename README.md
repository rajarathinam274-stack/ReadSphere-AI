# ReadSphere AI

A digital library for books you have the right to share. Readers browse a catalogue, take books from a 3D rack, read them in the browser, and keep private highlights and notes. Librarians add books, record the rights for each edition, and import PDF and EPUB files. A book's text opens only when its rights allow it.

## What it does

**For readers**
- **Discover:** search the catalogue, or look further in [Open Library](https://openlibrary.org).
- **My Library:** a book rack that shows reading progress. Books come off the shelf, open and turn their pages.
- **Reader:** chapters, search inside the book, text size and spacing, keyboard reading, bookmarks, and highlights in four colours.
- **My Annotations:** highlights, notes and bookmarks from every book on one page.
- **Account:** export your data or delete your account. Reading history and annotations are private.

**For librarians**
- Add books by hand, or take their details and cover from Open Library. This never copies a book's text.
- Record and verify the licence of each edition: whether it may be stored, processed and displayed, where, and until when.
- Import EPUB and PDF files, review them, and approve or remove them. Scanned PDFs without text are flagged, not read.
- Suggest subjects and concepts for a book with small, measured language models, then accept or correct them. See the [evaluation report](docs/evaluations/M4_NLP_BASELINE_REPORT.md).

There are four roles: reader, researcher, librarian and administrator. Changes to books, rights and roles are kept in an audit log.

## Run it on your computer

### With Docker

1. Copy the settings file, then replace every `CHANGE_ME` value and the database password in `.env`. The password appears twice: in `POSTGRES_PASSWORD` and in `DATABASE_URL`.
   ```bash
   cp .env.example .env
   ```
2. Start everything:
   ```bash
   docker compose up --build
   ```
3. Open `http://localhost:5173`. The API's own documentation is at `http://localhost:8000/api/v1/docs`.

### With Python 3.12 and Node 20

This uses a SQLite file in `backend/`, so no database server is needed.

1. Start the API:
   ```bash
   cd backend
   python -m venv .venv
   source .venv/bin/activate        # on Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
   alembic upgrade head
   uvicorn app.main:app --reload --port 8000
   ```
   The API does not start without a `SECRET_KEY`. A new key signs everyone out. In PowerShell, set it with `$env:SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(48))"`.
2. In a second terminal, start the site and open `http://localhost:5173`:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

### Become a librarian

The library starts empty, and new accounts are readers. Register in the site, promote your account, then sign out and in again.

```bash
# With Docker
docker compose exec backend python -m scripts.promote_librarian YOUR_EMAIL
# With Python, in backend/ with the virtual environment active and SECRET_KEY set
python -m scripts.promote_librarian YOUR_EMAIL
```

## Put it online

- [A small private test on Google Cloud](docs/GOOGLE_CLOUD.md): one script, open only to the Google accounts you invite. It has not yet been run on a real project.
- [Deployment and EPUB imports](docs/DEPLOYMENT.md): your own server with Docker Compose, and what to arrange before a public launch.

## Check your changes

```bash
cd backend && pytest && ruff check app tests
cd frontend && npm run build
```

The frontend build also checks types. There are no automated frontend tests in the repository yet. Read [CONTRIBUTING.md](CONTRIBUTING.md) before you open a pull request.

## How it is built

| Part | Made with | Where |
| --- | --- | --- |
| Site | React, TypeScript, Vite, Tailwind CSS | `frontend/` |
| API | FastAPI, SQLAlchemy, Alembic | `backend/` |
| Language models | scikit-learn | `backend/app/services/` |
| Database | PostgreSQL 16, or SQLite for development | |
| Containers and hosting | Docker Compose, Google Cloud Run | `docker-compose.yml`, `infrastructure/` |

Docker Compose also starts Redis and Neo4j. They are there for planned work, and the application runs without them: uploads leave a note in Redis that nothing reads yet, and Neo4j is not used.

## Planned, not built

Search by meaning, answers that cite their sources, recommendations, a knowledge graph of books, a personal knowledge profile, and a research assistant. The [implementation plan](docs/IMPLEMENTATION_PLAN.md) has the order.

## More documents

- [Requirements](docs/requirements/SRS.md) and [architecture](docs/architecture/ARCHITECTURE.md)
- [Content rights](docs/licensing/CONTENT_RIGHTS.md) and [data sources](docs/datasets/DATASET_CARD.md)
- [Project audit](docs/PROJECT_AUDIT.md)
- Plans for the [knowledge graph](docs/architecture/KNOWLEDGE_GRAPH.md) and the [personal knowledge profile](docs/architecture/KNOWLEDGE_TWIN.md)

## Licence

The code is under the [MIT Licence](LICENSE). It includes three fonts under the SIL Open Font License, whose texts are in `frontend/src/library/fonts/`. The third-party assistant skills in `.claude/skills/` have their own licences, listed in [their README](.claude/skills/README.md). No books are included: supply only content you have the right to use.
