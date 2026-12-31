# Deployment and EPUB imports

For a small private test on Google Cloud, follow [its own guide](GOOGLE_CLOUD.md) instead of the steps below.

The Docker Compose stack builds a static frontend served by nginx. Requests to `/api/` are proxied to FastAPI, so browsers do not need a localhost API URL. PostgreSQL stores catalogue data and imported chapter text in the `postgres_data` volume. Back up that volume and test restores before using real data.

1. Copy `.env.example` to `.env`. Set a unique, strong `SECRET_KEY` and replace the database and Neo4j passwords. Ensure `DATABASE_URL` matches the PostgreSQL credentials. Never commit `.env`.
2. Run `docker compose up --build -d`. The frontend is on port 5173; the backend runs migrations on startup. Put a TLS-terminating reverse proxy in front of the frontend and restrict direct access to the database, API, Redis and Neo4j ports. Configure firewall rules, backups, monitoring and a domain before exposing it publicly.
3. Register an account in the UI. From a trusted host shell, promote it with `docker compose exec backend python -m scripts.promote_librarian YOUR_EMAIL`. Sign out and back in. Only trusted librarians should receive this role.
4. In Librarian, add a book, then import an EPUB into that book. The librarian must document and verify actual permission for storage, processing and display in the relevant jurisdiction. Do not import books without authorization. The importer extracts text in spine order into the existing reader; it does not preserve formatting, images, DRM, or the original EPUB. EPUBs are limited to 20 MB compressed and 50 MB uncompressed. Only UTF-8 HTML/XHTML spine items are supported. The PDF and EPUB upload panel accepts files up to `MAX_UPLOAD_BYTES` (50 MB by default); if you raise it, raise `client_max_body_size` in `frontend/nginx.conf` as well.

This repository is a starting point, not a production security certification. Before a public launch, arrange a security review, rate limiting, operational monitoring, a backup/restore plan, privacy/legal review, and production infrastructure. Do not use the default Compose development passwords. Book content is not bundled; supply content you are licensed to use.
