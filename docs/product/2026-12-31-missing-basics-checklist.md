# Missing Basics — table-stakes audit

> **Date:** 2026-12-31 · **Branch:** `arena/6773b79b-readsphere-ai`
> Companion to [`2026-12-31-status-gamestorm-frontend-review.md`](2026-12-31-status-gamestorm-frontend-review.md).
> Everything below is verified against the code in this checkout, with the file that proves it. Tick boxes as they land.

The question was: *are any basic elements or necessary features missing?* Yes — mostly not glamorous ones. Three of them are bugs a real user hits on day one (§1.1, §1.2, §1.3). The AI milestones are the ambition; this file is the floor.

---

## 0. What already exists (don't rebuild these)

These are usually the things projects *forget*, and they're here:

- ☑ Rights gating enforced server-side on every full-text path (`services/rights_policy.py`, `api/v1/books.py:259`)
- ☑ Audit log on privileged actions + `X-Trace-Id` on every response (`app/main.py`)
- ☑ Data export (`GET /users/me/export`) and server-side erasure (`DELETE /users/me`)
- ☑ 4-role RBAC with ownership checks; 31 passing tests including privacy and expiry
- ☑ Private object storage with path-traversal guard; magic-byte + SHA-256 validation
- ☑ Health endpoints + Docker Compose healthchecks on all four services
- ☑ Auth rate limiting on `register`/`login` (`api/v1/auth.py:38,78`)
- ☑ Token revocation on logout (`revoked_tokens` table)
- ☑ Touch targets ≥ 44 px and `prefers-reduced-motion` honoured in the frontend
- ☑ Self-hosted fonts with their OFL licences committed alongside

---

## 1. Blockers — fix before a stranger uses this

### 1.1 Nobody who forgets their password can ever get back in
`auth.py` exposes `register`, `login`, `logout`. That's the whole surface. No reset, no email verification, no change-password, no refresh.

| Missing | Consequence |
|---|---|
| Password reset | One forgotten password = permanently locked account, admin intervention only |
| Email verification | `email` is unverified text; anyone can register as `librarian@yourlibrary.org` |
| Change password | User cannot rotate a leaked credential |

**Also:** there is no email infrastructure at all — no SMTP in `.env.example`, no mailer module. All three above need it. **Size: M** (a `password_reset_tokens` table + 2 endpoints + one mailer + 2 screens).

### 1.2 ~~The app logs everyone out silently after 60 minutes~~ — **FIXED 2026-12-31**

> Fixed: a 401 on any token-bearing request now calls one handler in `api.ts` (`setUnauthorizedHandler`) which ends the session, clears the saved token, and lands on sign-in with *"Your session expired. Sign in again to keep reading — nothing you had already saved is lost."* The remaining work below is the httpOnly-cookie/refresh half, which is a design change rather than a bug fix.
Tokens live 60 minutes (`security/tokens.py:29`), there is **no refresh token**, and the JWT is stored in `localStorage` (`App.tsx:12`). A 401 clears the token — but only on the *next profile load*, not on a failed read/save. So a reader 61 minutes into a chapter gets `Request failed (401)` on "Save highlight", with no prompt, and loses the annotation.

Three parts to the fix: httpOnly cookie session (or a refresh flow), a single 401 interceptor in `api.ts` that routes to sign-in and preserves the intended action, and a "session expired — sign in to keep reading" banner. **Size: M.**

### 1.3 ~~"Delete my account" is implemented and unreachable~~ — **FIXED 2026-12-31**

> Fixed: Profile now has a danger zone that calls `api.deleteMe`, with a typed `DELETE` confirmation, a disabled button until then, an inline "export first" link, and a plain-language note on what is removed and what is retained for audit. Verified end-to-end: `DELETE /users/me` → 204, the token stops working, the user row is gone.
`DELETE /users/me` exists, is tested, and `api.deleteMe` is defined at `api.ts:80` — **nothing in the UI calls it.** The Profile screen (`App.tsx`, `tab === "profile"`) shows name/email/role and one button: *Export My Data*. Meanwhile the docs promise delete.

For an app that stores reading history, highlights and notes — and especially under India's DPDP Act 2023, where erasure on request is the point — a privacy control that only exports is a compliance hole, not a missing nicety. **Size: S** (button + confirm dialog + typed-confirmation).

### 1.4 ~~Discover silently truncates the library at 20 books~~ — **FIXED 2026-12-31**

> Fixed: Discover requests `limit=20&offset=0`, tracks `total`, and shows *"Showing 20 of 25 books"* with a **Load more** button (disabled while loading). Verified against a 25-book catalogue: page 1 = 20, page 2 = 5, no overlap, page sizes sum to `total`.
`GET /books` paginates properly — `limit` default **20**, max 100 (`api/v1/books.py:62-63`). `MyLibrary` loops through pages correctly (`MyLibrary.tsx:36-41`). **Discover does not**: `loadBooks()` calls `api.listBooks({ q, include_unpublished })` and renders `data.items` with no `limit`, no offset, no "load more".

So with 300 titles, Discover shows 20 and gives no hint the rest exist. The most likely first reaction from a librarian evaluating this: *"it only has 20 books."* **Size: S.**

### 1.5 No error boundary, no global exception handler
- Frontend: no React `ErrorBoundary` anywhere. One thrown render error blanks the whole app to a white screen.
- Backend: no `@app.exception_handler` in `main.py`. An unhandled 500 returns Starlette's plain `Internal Server Error` with **no `X-Trace-Id` in the body**, so the id printed in the header is the only thread to pull.

**Size: S** — 30 lines each, and it converts every future incident into a diagnosable one.

### 1.6 Upload limit says two different things
`MAX_UPLOAD_BYTES` defaults to **50 MB** (`core/config.py:76`) while nginx caps bodies at **21 MB** (`frontend/nginx.conf`, `client_max_body_size 21m`). A 30 MB PDF passes app validation and is rejected by the proxy with a bare 413 the frontend renders as a generic failure. Align them and surface the real limit in the UI before the file is chosen. **Size: S.**

### 1.7 Zero security headers, minimal HTML head
`nginx.conf` sets no `Content-Security-Policy`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy` or HSTS; `index.html` has a `<title>` and nothing else — **no favicon, no meta description, no Open Graph card, no `theme-color`, no `robots.txt`, no manifest**. Shared links render as blank grey boxes. **Size: S.**

---

## 2. Library basics (the domain-specific floor)

| # | Missing | Why it's a basic for *this* product | Size |
|---|---|---|---|
| 2.1 | ☐ **Cover images** — no `cover_url` field on `books` or `editions` anywhere | Every library UI is judged by its covers. The mockup had to fake them with CSS gradients. Also the single biggest visual upgrade per hour spent. | M |
| 2.2 | ☐ **Metadata shown**: `subtitle` is in the schema and never rendered; `isbn_10/isbn_13`, `publisher`, `publication_date` exist on `editions` and appear in no screen | The catalogue currently shows title, author, blurb — a book cannot be identified or cited from it | S |
| 2.3 | ☐ **Page/word counts** | Needed for "12 min left", length filters, and progress that means something | S |
| 2.4 | ☐ **"My annotations" screen** — `GET /highlights`, `/notes`, `/bookmarks` all exist and return everything; **no screen lists them outside a book** | Highlights are write-only today: you can make one and never find it again. The API is already paid for. Highest value-per-hour item in this table. | S |
| 2.5 | ☐ **Edit a note** — `api.updateNote` exists (`api.ts:209`), no UI calls it | You can create and delete notes, never fix a typo | S |
| 2.6 | ☐ **Confirmation on destructive actions** — no `confirm()` anywhere; deleting a file, note, highlight or bookmark is one click | Especially the librarian file removal, which deletes stored objects | S |
| 2.7 | ☐ **Citation export** (BibTeX / RIS / plain "Cite this") | A research library that can't produce a citation isn't one. Cheap and very visible. | S |
| 2.8 | ☐ **Bulk / standard metadata import** (CSV, Dublin Core, MARC21) and export | Real librarians do not add 400 books one form at a time; without this, adoption stops at ~50 titles | L |
| 2.9 | ☐ **Copies, loans, concurrency limits** — rights are boolean (`allow_display`); no seat count, loan period, or waitlist | Institutional licences are priced and enforced per concurrent user. This is the gap between "demo" and "sellable to a college". | L |
| 2.10 | ☐ **Duplicate record merge** — files dedupe by checksum, catalogue records don't dedupe at all | Two librarians, one title, two records, no way to merge | M |
| 2.11 | ☐ **Collections / reading lists / series** | The standard way libraries group things; also what M7 recommendations would attach to | M |
| 2.12 | ☐ **Recently viewed / search history** | Cheap wayfinding for a returning reader | S |
| 2.13 | ☑ **Reproducible seed data** — `backend/scripts/seed_demo.py` (6 books, 13 chapters, verified rights, 2 accounts, idempotent, `--force` to re-seed) — `backend/scripts/` has only `evaluate_nlp_baselines.py` and `promote_librarian.py` | ~~A fresh clone opens an empty library, so no one — including CI and a reviewer — can see the product working.~~ Fixed: `python scripts/seed_demo.py` after `alembic upgrade head`. | S |

**Note on 1.3's cousin:** `user_preferences` (language, interested subjects, reading goal) is fully writable via `PATCH /users/me`, and **no screen sets it**. M7's cold-start onboarding has nowhere to collect its cold-start input yet. **Size: S.**

---

## 3. Web-app basics

| # | Missing | Notes | Size |
|---|---|---|---|
| 3.1 | ☐ Router / real URLs | No `/read/:editionId/chapter/:n`; Back exits the app; nothing is shareable (covered in the main review) | M |
| 3.2 | ☐ 404 and "not found" states | The SPA has no route concept, so any bad path falls through to Discover | S |
| 3.3 | ☐ Network resilience — no retry/backoff, no request cancellation, no offline indicator | Fast tab switching fires overlapping `loadBooks` calls with no abort; a dropped connection shows "Could not load catalogue" and nothing else | M |
| 3.4 | ☐ Session-aware forms — inline field errors, disable-while-submitting on all submits, `autocomplete` on email/password | Auth form shows one global error banner for everything | S |
| 3.5 | ☐ Toasts that dismiss | Status/error banners are static and stay until the next action overwrites them | S |
| 3.6 | ☐ i18n scaffolding | Every string is hardcoded English; retrofitting is far more expensive than starting with a `t()` now (§F of the idea pool) | M |
| 3.7 | ☐ Loading skeletons | Only the rack has one; Discover jumps from "Loading catalogue..." to a grid | S |
| 3.8 | ☐ PWA manifest + service worker | Offline reading is a stated India-market advantage | M |
| 3.9 | ☐ Light/sepia theme toggle | Dark-only today; a reader for long sessions needs a paper mode | S |

---

## 4. Trust & legal basics (India DPDP Act 2023, plus institutional buyers)

| # | Missing | Why it blocks | Size |
|---|---|---|---|
| 4.1 | ☐ Privacy notice page | You process reading history, highlights and notes — the most personal data in the app. DPDP requires a notice *before* collection. | S |
| 4.2 | ☐ Terms of use / acceptable use | Especially for a librarian uploading copyrighted files | S |
| 4.3 | ☐ Consent capture at signup with purpose | Currently register → login, no notice, no acknowledgement, no record of it | S |
| 4.4 | ☐ Retention policy + deletion timeline stated | "We delete within N days of request" — currently unspecified anywhere | S |
| 4.5 | ☐ Grievance/contact route | DPDP requires a named contact; no support or contact surface exists in the UI | S |
| 4.6 | ☐ Accessibility statement with a WCAG target | First question from most institutional procurement | S |
| 4.7 | ☐ Reader-facing rights explanation | "Why can't I open this book?" — the rights logic is excellent and completely invisible to users | S |
| 4.8 | ☐ Token storage migration | `localStorage` + no CSP = any XSS becomes account takeover; httpOnly cookie pairs with §1.2 | M |

> None of §4 is engineering-heavy. All of it is the difference between a project and a product an institution will sign for.

---

## 5. Ops basics

| # | Missing | Notes | Size |
|---|---|---|---|
| 5.1 | ☐ Backups + restore | Postgres **and** `private_storage` are the two unrecoverable things; no script, no doc, no schedule | S |
| 5.2 | ☐ Metrics endpoint | No Prometheus, no request counters, no latency histograms (planned M11) | M |
| 5.3 | ☐ Error tracking | No Sentry (frontend or backend); a user-reported bug has no stack trace | S |
| 5.4 | ☐ Structured logs | `X-Trace-Id` exists but logs are default-format; trace id isn't in them | S |
| 5.5 | ☐ Coverage measurement | No `pytest-cov`, no threshold — 31 tests, unknown coverage | S |
| 5.6 | ☐ Dependency + secret scanning | No Dependabot, no `pip-audit`, no secret scan in CI | S |
| 5.7 | ☐ Rate limits beyond auth | `/nlp/evaluate` trains scikit-learn models on demand and is **unrestricted**; same for ingestion upload and export — an authenticated user can pin the CPU | S |
| 5.8 | ☐ Staging environment | Only "docker compose up" on a laptop; no place to try a migration first | M |
| 5.9 | ☐ Migration downgrade test | CI runs `upgrade head` only; `downgrade` is untested and will be needed on the first bad migration | S |
| 5.10 | ☐ Lint + tests in CI for all branches | Covered in the main review: Ruff is configured but never run, and CI skips working branches | S |

---

## 6. If you only do ten (about a week, in this order)

| Order | Item | Why first | Size |
|---|---|---|---|
| 1 | ~~§1.3 Delete-account button + confirm~~ ✅ done | Legal exposure, 2 hours, API already done | S |
| 2 | ~~§1.4 Discover pagination~~ ✅ done | Makes the library look as big as it is | S |
| 3 | §2.4 "My annotations" screen | Turns write-only highlights into a reason to come back | S |
| 4 | §1.5 Error boundary + 500 handler with trace id | Every future bug becomes diagnosable | S |
| 5 | §1.1 Password reset (+ minimal mailer) | Removes the "locked out forever" class | M |
| 6 | ~~§1.2 Session expiry handling~~ ✅ done (cookie/refresh half remains) | Stops silent data loss mid-reading | M |
| 7 | §1.7 Security headers + favicon/meta | Cheap credibility | S |
| 8 | §2.13 Seed script | Gives you a demo, a CI fixture and a screenshot source | S |
| 9 | §5.1 Backup/restore runbook | One afternoon; prevents the unrecoverable | S |
| 10 | §4.1 + §4.3 Privacy notice + consent | Prerequisite for any institutional conversation | S |

---

## 7. Not now (say no on purpose)

MFA, SSO/SAML, mobile apps, social feeds, real-time collaboration, MLflow, Neo4j wiring, DVC pipelines, a design-token CMS. All defensible later; none of them is why someone would come back tomorrow. The M5 semantic search is a better bet than any of these — and it isn't even started.
