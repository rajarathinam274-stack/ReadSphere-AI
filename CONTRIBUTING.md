# Contributing to ReadSphere AI

## Branching & Commits

- `main`: stable releases
- `develop`: integration branch
- `feature/<scope>`: short-lived feature branches
- Follow [Conventional Commits](https://www.conventionalcommits.org/): `feat(auth): ...`, `fix(books): ...`, `docs: ...`, `test(api): ...`.

## Engineering Rules

1. Never commit `.env`, API keys, tokens, or copyrighted/private book files.
2. All API routes must enforce server-side authentication, role permissions, and resource/rights checks.
3. Every full-text book file must link to a verified `content_rights` record before processing or display.
4. Keep documentation, schema docs, and requirements status synchronized with actual verified code.
5. Run backend tests and frontend typecheck/build before opening a pull request.
