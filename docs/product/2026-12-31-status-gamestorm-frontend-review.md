# ReadSphere AI — Repo Status, Gamestorm Kit & Frontend Review

> **Date:** 2026-12-31 · **Branch:** `arena/6773b79b-readsphere-ai` (from `main` @ `86e2be5`)
> **Scope:** verified state of the repo, a facilitated idea session to run next, and a prioritised frontend improvement plan with three concrete directions.
> **Interactive companion:** [`docs/product/mockups/library-directions.html`](mockups/library-directions.html) — three clickable design directions + a "today" recreation.

---

## 0. What I verified (not what the docs claim)

Everything below I ran or read in this checkout today. Commands are reproducible.

| Check | Result | How |
|---|---|---|
| Backend test suite | **31 passed** in 10.3 s | `pip install -r requirements.txt && pytest -q` |
| Backend lint (Ruff, configured in `pyproject.toml`) | **24 errors** (mostly line length / import order in `alembic/versions/*`) | `ruff check .` |
| Frontend typecheck + build | **Clean** — 42 modules, JS 224 kB (69.9 kB gzip), CSS 32.5 kB (7.8 kB gzip) | `npm install && npm run build` |
| Frontend tests / lint | **None** — no Vitest, Playwright, ESLint or Prettier in `frontend/package.json` | read |
| API surface | **50 route handlers** across 10 routers, 22 ORM tables, 4 Alembic migrations | `grep @router` / `grep __tablename__` |
| Milestone truth | M1–M4 code present. **No `pgvector`, `embedding`, rerank, Neo4j or RAG code anywhere in `backend/app`** → M5 is genuinely unstarted | grep |
| Git history | **1 commit total.** All app code + `.claude/` skills shipped in a single "fix(frontend): give the header a menu" commit | `git log` |
| Repo weight | `.claude/skills` **7.0 MB**, `docs` **4.8 MB**, app code ~0.8 MB | `du -sh` |
| Screenshots | **Stale and orphaned** — `docs/screenshots/07-my-library.png` shows the old UUID-list library; the code now renders the book rack. No doc links to them | read + `grep` |
| CI | Runs only on `main`/`develop`. Backend: `pytest` + `alembic upgrade head`. Frontend: `npm run build`. **No Ruff step, no frontend tests** | read `.github/workflows/ci.yml` |

**Health summary:** the backend is in better shape than the README implies (31 green tests, real rights enforcement, real provenance rules); the frontend builds but has **no safety net at all**; the docs have drifted from the code; and the repo carries 12 MB of tooling/docs around 0.8 MB of product.

### The five findings that matter most

1. **There are two design systems fighting in one app.** Discover/Auth/Profile/Librarian/Reader are dark slate + indigo Tailwind cards. "My Library" is a warm walnut-and-paper *bookshelf* (`frontend/src/library/*`, 1.5 k lines of bespoke CSS with self-hosted Literata / Sorts Mill Goudy / League Gothic). The best craft in the repo is the metaphor nobody else uses.
2. **The core activity is the weakest screen.** `ReaderView.tsx` (504 lines) has no font-size, line-height, measure or theme controls, no keyboard chapter navigation, and highlights are captured by copying text into a sidebar form — not by selecting text and acting on it.
3. **Two readers exist.** `ReaderView.tsx` (Tailwind, annotation tools) and `library/OpenBook.tsx` (733 lines, animated page-turn, covers, contents). They will diverge. One of them should win.
4. **No router, no URL state.** `App.tsx` is 699 lines holding every view and all state in `useState` + tab strings. A reader can't bookmark a page, share a link, or press Back. Deep links are impossible by construction.
5. **Accessibility is half-done.** The rack has genuinely good work (focus return on close, `aria-label`s, arrow-key roving, `sr-only` status, touch targets ≥ 44 px), but the app has **zero `focus-visible` styles**, **no skip link**, and only two `aria-live`/`role="status"` regions — so every status and error banner is silent to screen readers.

---

## 1. Where the project actually stands

| Milestone | Status | Evidence in repo | Risk |
|---|---|---|---|
| M1 Foundation & rights-aware catalogue | ✅ Done | 22 tables, 4-role RBAC, 50 endpoints, migration `0001` | — |
| M2 Reader & annotations | ✅ Done (functionally) | `reader.py` 13 endpoints, `ReaderView.tsx` | UX debt, see §4 |
| M3 Ingestion pipeline | ✅ Done | `PrivateObjectStorage`, PDF/EPUB parsers, idempotent jobs | — |
| M4 NLP baselines | ✅ Done | TF-IDF + LogReg/SVC, concept provenance, eval report | — |
| M5 Semantic search | ⛔ Not started | zero embedding code; compose already has pgvector + Neo4j | **This is the product's headline promise** ("intelligent") and it does not exist yet |
| M6–M12 | ⛔ Not started | — | scope is large; see §2 |

**Read that as:** the foundations and the boring-but-critical rights machinery are real, and the "AI" in the name is still the weakest-evidenced part. Anything that makes M5/M6 visibly true is worth more than another feature in the catalogue.

---

## 2. Gamestorming: a session you can run next week

Gamestorming games exist to convert vague ambition into decisions. ReadSphere has five genuinely open questions: *who is it for, what is the promise, what do we cut, where does trust come from, and what does reading feel like.* One game per question, one day.

### Rules for the room (say these out loud)
- Diverge before you judge. No criticism while generating.
- Write first, talk second (brainwriting beats brainstorming: everyone writes 3 ideas on cards before anyone speaks).
- Quantity, then merge — duplicates become one card with two votes.
- Yes-and, never yes-but.
- One facilitator, one timekeeper, a visible timer, sticky notes or FigJam.
- Photograph/export every board into `docs/product/gamestorm/` at the end of each round.

### The day (≈ 5 h 45 m, one facilitator, 4–7 people)

| # | Time | Game | The question it answers | Prompts specific to ReadSphere |
|---|---|---|---|---|
| 1 | 40 m | **Speed Boat** | What drags us back, what pushes us forward? | Anchors: rights clearance per title, no full-text catalogue, English-only, no search API, one dev, no design system. Engines: rights-verified corpus, provenance-first design, the reading rack, librarian workflow, M4 baselines already measured. Draw the boat; place anchors; vote the heaviest three. |
| 2 | 45 m | **Cover Story** | What is the promise of v1.0? | Write the 1 January 2027 product page + one reader testimonial. Force the answers: *who* is on the cover (student? researcher? librarian? the institution?), *what changed for them*, and the single sentence they'd repeat to a friend. |
| 3 | 30 m | **Forced Analogy** | What should this feel like? | "A library is like a ___." Pick three: a railway platform, a temple reading room, a sabha hall, a WhatsApp study group, a research desk. For each, list what the *interface* would have to do. This is where the shelf metaphor earns its keep or doesn't. |
| 4 | 45 m | **Bodystorming / Empathy Map** | The reading moment, physically | One person is a second-year student on a 4-stop bus ride with 1.5 GB/day data, thumb on a ₹12,000 phone, sunlight on the screen. Act out "open a book, find the paragraph, save a highlight." Note every point of friction as a card. Repeat as: a librarian clearing rights for 40 titles. |
| 5 | 30 m | **Remember the Future** | Sequenced path, not wishlist | Timeline from today to v1.0 release. Each team member places three cards: "already done", "must happen", "would be lovely". The gap between column 1 and 2 is the real backlog. |
| 6 | 60 m | **Affinity Map + Dot Voting** | What wins | Dump every card from games 1–5, cluster silently, name clusters, then 3 dots each (one dot max per cluster for the first two). Output: an ordered top-10 — this is §3, re-ranked by the room. |
| 7 | 40 m | **Pre-Mortem** | Why did v1.0 fail? | "It's June 2027 and ReadSphere v1.0 is dead." Write the obituary headline. Expect: *"it stored books we had no right to store"*, *"search gave answers it couldn't cite"*, *"the reader was worse than a PDF"*, *"only its author ever used it"*. Each cause becomes a guardrail to put in the plan now. |
| 8 | 30 m | **My Favourite No** | What we refuse to build | Each person argues for killing one thing on the board and names what it saves. Write the kill list into `IMPLEMENTATION_PLAN.md` as explicit non-goals for v1.0. |

**Remote variant:** run 1, 2, 4, 6 in FigJam/Miro with 5-minute silent writing rounds; skip Bodystorming, keep the Pre-Mortem (it always pays).

**What you leave with:** a ranked top-10, a one-sentence promise, a kill list, and a pre-mortem guardrail list. That is a much better input to M5–M8 than another requirements pass.

---

## 3. Idea pool (starter cards for game 6)

Tags: **S** = days, **M** = 1–2 weeks, **L** = a milestone. "Feeds" = which milestone it accelerates.

### A. Reading experience — the thing users actually do
| Idea | What it changes | Effort | Feeds |
|---|---|---|---|
| Reader typography panel (size, measure, line-height, sepia/night) | Turns a web page into a reader; single biggest retention lever | S | M2 |
| Select-to-act popover (highlight colour, note, define, "ask about this") | Kills the copy-into-a-form flow that exists today | M | M2/M6 |
| Resume anywhere: "continue at the exact paragraph", cross-device | Makes the rack's `chapter:N` location human | S | M2 |
| Keyboard-first reading (←/→ chapters, `h` highlight, `/` search, `Esc`) | Researcher-grade speed; also accessibility | S | M2 |
| Auto-generated audio (TTS) per chapter | Commute + low-vision use; complements M6 | M | M6 |
| Reading stats that respect privacy (minutes, streak — local-first, opt-in) | Motivation without surveillance | S | M9 |

### B. Discovery & search — M5, where "AI" gets proved
| Idea | What it changes | Effort | Feeds |
|---|---|---|---|
| Search-first home with a `⌘K` command bar across catalogue + your notes | One entry point instead of two search boxes | M | M5 |
| Hybrid retrieval (Postgres FTS + pgvector) with a visible "why this result" line | Evidence culture, from the search box onward | L | M5 |
| Facets that matter here: *readable now* (rights cleared), subject, language, length, "I've started this" | Rights-awareness as a first-class filter, not a badge on a card | S | M5 |
| Zero-result rescue: spell fix, synonyms, "request this title from the librarian" | Turns dead ends into demand signal | S | M5/M7 |
| Saved searches + alerts ("tell me when a rights-verified Tamil edition appears") | Brings people back without email spam | M | M7 |

### C. Trust & AI (the differentiator nobody else can copy quickly)
| Idea | What it changes | Effort | Feeds |
|---|---|---|---|
| Citation drawer: every answer shows the exact passage, page, rights status, and a "not in my library" abstention | The product's whole claim to seriousness | L | M6 |
| "No-quote mode" for titles whose licence forbids LLM transmission (per-rights policy routing) | Converts a legal blocker into a feature | M | M6 |
| Answer confidence + eval badge shown in-product (from M4/M6 reports) | Marketing that is also engineering honesty | S | M6/M11 |
| Prompt-injection test suite published as a doc | Makes security visible to institutions reviewing you | S | M6/M12 |

### D. Knowledge Twin & study — the "learning" half of the promise
| Idea | What it changes | Effort | Feeds |
|---|---|---|---|
| Concept map of *my* understanding, with the passages that support each claim | The documented Knowledge Twin, made visible | L | M9 |
| Spaced review queue built from highlights you already made | Zero extra effort; uses existing data | M | M9 |
| "Explain this back" — write 3 lines, get a cited gap analysis | Assessment that isn't a multiple-choice quiz | L | M9/M10 |
| Exam/syllabus mode (map a unit's syllabus to catalogue subjects) | Local relevance: TN school/university syllabi | M | M7/M9 |

### E. Rights & ops — the unglamorous moat
| Idea | What it changes | Effort | Feeds |
|---|---|---|---|
| Rights dashboard: corpus size by status, expiring grants, titles awaiting evidence | Turns compliance into a screen a librarian enjoys | M | M3/M12 |
| One-click "attribution block" copy for each edition | Publishers and authors become allies | S | M3 |
| Public-domain intake helper (Project Gutenberg → verified draft records) | Populates the corpus without legal risk | M | M3 |
| Per-title "why can't I read this?" explainer for readers | Reduces support load and builds trust | S | M2 |

### F. India / Tamil-language access (under-exploited advantage)
| Idea | What it changes | Effort | Feeds |
|---|---|---|---|
| Tamil + Devanagari rendering and search (Unicode normalisation, transliteration, Tamil stopwords) | Opens the actual local market; nobody ships this well | L | M5 |
| Bilingual UI with Tamil labels for the reader shell | Credibility with public libraries and colleges | M | M12 |
| Low-bandwidth mode: text-first, no web fonts, ≤ 60 kB initial payload | Reading on real connections | S | M12 |
| Offline chapter cache (PWA) | Commute reading without data | M | M12 |

### G. Growth & shape of the thing (pick from these deliberately)
| Idea | What it changes | Effort | Feeds |
|---|---|---|---|
| Institution-first packaging: one librarian account, N reader seats, corpus + audit export | The only realistic revenue path for a rights-aware library | M | M12 |
| Demo corpus that is legally bulletproof (public domain + own sample texts) publicly hosted | Lets strangers evaluate without signup | S | M12 |
| "Reading room" shared shelves for a class or book club | Social loop that doesn't need a social network | L | M7 |
| Published evaluation reports as the marketing site (`/evals`) | Researchers trust numbers, not adjectives | S | M11 |

---

## 4. Frontend review and improvement plan

### 4.1 What is already good (don't lose it)
- **`frontend/src/library/*` is the best craft in the repo.** The rack measures fonts before laying out spines (with a 1.5 s timeout guard), handles keyboard roving with arrow keys, returns focus to the exact book when the open book closes, and has a `RackPlaceholder` skeleton with `role="status"`. That is senior-level work.
- Self-hosted fonts with licence files beside them (`fonts/*-OFL.txt`) — correct, and rare.
- Touch targets at `min-h-11` (≥ 44 px) across the app, and `prefers-reduced-motion` honoured in the page-turn.
- One shared `types.ts` + a single `api.ts` — the contract is centralised and typed.

### 4.2 P0 — correctness and trust (do these first, ~3–4 days)

| # | Problem | Fix | Where |
|---|---|---|---|
| 1 | Two visual languages; the app changes world when you click "My Library" | Pick one: warm paper/walnut as the product's skin, slate only for internal tools (Librarian). See §4.5 direction B. | `App.tsx`, `library/library.css` |
| 2 | No `focus-visible` styles anywhere (0 occurrences) | One token + one global rule; brass ring on paper, paper ring on walnut | `src/index.css` |
| 3 | No skip link, no `aria-live` on banners (2 in total) | `<a class="skip" href="#main">`, `<main id="main" tabindex="-1">`, wrap status/error banners in `role="status"`/`role="alert"` | `App.tsx` |
| 4 | No router → no shareable or bookmarkable state; Back exits the app | `react-router` (or a 40-line hash router): `/discover?q=`, `/library`, `/read/:editionId/chapter/:n` | `App.tsx` (699 lines) |
| 5 | Screenshots stale + orphaned; README shows no UI | Re-capture after P0, add `docs/screenshots/README.md` with the capture recipe, link 3 images from `README.md` | `docs/screenshots/*` |
| 6 | CI never runs on working branches; Ruff configured but unenforced | `on: push` all branches; add `ruff check .` step; `ruff --fix` the 24 existing errors | `.github/workflows/ci.yml` |
| 7 | Zero frontend tests | Vitest + Testing Library on `rackBooks.layOutShelves`, `bookPages.paginateChapter`, `api.request` error mapping; Playwright smoke: sign in → discover → open book → save highlight | `frontend/` |

### 4.3 P1 — the design system (1–2 weeks, unblocks everything after)

**The problem isn't taste, it's that there's no shared vocabulary.** 4,486 lines of frontend with utility classes copy-pasted per element ("rounded border border-slate-800 bg-slate-900/70 p-4" appears across five files) and one bespoke CSS island.

Proposal — `src/ui/` + a token layer:

1. **`src/theme.css`** — one place for the palette the rack already invented: `--paper #f4ecdb`, `--paper-2`, `--ink #241b12`, `--ink-soft`, `--walnut #4a3427`, `--walnut-2`, `--brass #a97b36`, `--sage #3c5a49`, `--oxblood #7c2f28`, plus spacing/radius/shadow/elevation scales. Feed them into `tailwind.config.js` `theme.extend.colors` so `bg-paper`, `text-ink`, `border-walnut` work in both systems.
2. **Primitives** (~7 components, ~400 lines total, replaces hundreds of inline class strings): `Button` (primary/quiet/danger × 3 sizes), `Input`/`Field` (label + error + hint, wired to `aria-describedby`), `Card`, `Chip`/`Badge` (with the rights-status variants: verified / pending / restricted — colour + icon + text, never colour alone), `Toast`+`Banner` (auto `role`), `Dialog` (focus trap + `Esc` + restore), `Tabs`.
3. **`cn()` helper** + `clsx`-free tiny merge, so conditional classes stop being template-literal soup.
4. **One icon set** (Phosphor or Lucide, tree-shaken) — currently zero icons: every action is a text link ("Read", "Details & rights", "Refresh"), which is why the cards read like a database dump.
5. **Storybook (or a `/kitchen-sink` route)** — the fastest way to stop the drift recurring, since there's no designer reviewing PRs.

### 4.4 P2 — the reading surface (the retention bet)

`ReaderView.tsx` today: chapter list, in-book search, annotation sidebars. It works; it just isn't *pleasant*.

Ship, in this order:
1. **Typography controls** — font size (16→24 px in 4 steps), measure (55–75 ch), line-height, paper/sepia/night. Persist per user in `localStorage` now, `user_preferences` later (the table already exists).
2. **Selection popover** — select text → floating palette: 4 highlight colours, "add note", "search this book", and (M6) "ask about this passage". This single interaction converts annotation from a chore into muscle memory.
3. **Keyboard reading** — `←`/`→` chapter, `j`/`k` scroll, `/` in-book search, `Esc` close, `g` contents. Document it in a `?` overlay.
4. **Progress that means something** — replace `Progress: 33.3% (chapter:1)` with "Chapter 2 of 6 · 12 min left", computed from chapter word counts.
5. **Merge the two readers.** Keep `OpenBook`'s page-turn as an optional "Book view" and `ReaderView`'s tools as the default "Scroll view", sharing one annotation layer. Otherwise you maintain two readers forever.

### 4.5 Three directions (pick one; mockups are in the companion file)

Each opens the *same six books* from the repo's sample corpus, so the comparison is honest.

**A. Search-first (Library of Alexandria meets a command bar)**
Big centred search + facets + result rows with covers and a "readable now" chip.
*Optimises:* finding a specific thing fast; the M5 story; first impression of "intelligent".
*Costs:* cold, low browsing serendipity; the shelf craft disappears from the main path.

**B. Shelf-first (the rack becomes the product)**
Discover *is* a shelf: face-out covers in bays, subject labels, filters in a wooden rail, search in the top bar.
*Optimises:* warmth, memorability, browsing, consistency with My Library — one world, one metaphor.
*Costs:* worst case for 500-title catalogues; needs cover art to look good; more layout work per breakpoint.

**C. Study-first (a desk, not a catalogue)**
Signed-in home: Continue-reading hero, concepts due for review, "ask across my library", recommendations.
*Optimises:* daily return visits, the Knowledge Twin story (M9), measuring engagement.
*Costs:* needs M5–M9 data to be honest; a new visitor has nothing to see; more backend dependency.

**My recommendation: B for the shell, A's search bar in it, C as the signed-in home.**
Reason: the shelf is the only part of this product that is *not* interchangeable with any other digital library, and it already exists and already has good craft. Search-first becomes a single omnibox in the shelf's header (`⌘K`, searches catalogue + your highlights + in-book), so you don't have to choose between browsing and finding. Then B's weaknesses (large catalogues) are solved by the same search, and C's dashboard is where a returning reader lands. That gives one world, one metaphor, three entry points.

### 4.6 Budgets to hold the line (put these in CI later)
- Initial JS ≤ 250 kB raw / 80 kB gzip (currently 70 kB — headroom is real, don't spend it on a chart library).
- LCP < 2.0 s on a throttled 3G profile; no web-font blocking (preload the two used faces, `font-display: swap`; drop League Gothic from the main path if it isn't above the fold).
- WCAG 2.2 AA: every interactive element reachable and visible by keyboard, contrast ≥ 4.5:1 on the paper palette (verify `--brass` on `--paper` — it is borderline at small sizes; use `--ink` for body labels).
- Every list view has: loading skeleton, empty state with a next action, and an error state with retry. Today only the catalogue has all three.

---

## 5. If I had the next two weeks

| Days | Work | Why |
|---|---|---|
| 1 | Run the gamestorm session (§2). Write the ranked top-10 + kill list back into `IMPLEMENTATION_PLAN.md`. | Everything below depends on the one-sentence promise. |
| 2–4 | P0 items 2, 3, 6, 7 (focus, skip link, `aria-live`, CI on all branches + Ruff, Vitest/Playwright smoke). | Cheap, permanent, and they make every later PR safer. |
| 5–8 | `theme.css` tokens + 7 primitives + `cn()`, migrating Discover and Auth. Re-capture screenshots. | Stops the drift; makes direction B possible. |
| 9–10 | Router + URL state + "resume at paragraph". | Fixes the "Back button exits the app" bug class. |
| 11–14 | Shelf-first Discover per direction B, with the omnibox. | The visible transformation. |
| After | M5 properly: pgvector, hybrid retrieval, visible "why this result". | The name on the door. |

---

## 6. Three questions only you can answer

1. **Who is v1.0 for?** A student studying, a researcher citing, or a librarian/institution curating? Direction B vs C, the entire navigation, and whether Tamil ships first all hang on this.
2. **Language:** is English-only acceptable for v1.0, or is Tamil (bilingual UI + Tamil search) part of the promise? It is a large M5/M12 cost and a much larger differentiator.
3. **Is the shelf metaphor the product, or an easter egg?** If it's the product, I unify everything onto paper/walnut (direction B). If it's a delight reserved for My Library, I keep slate and just fix its craft — but then the two worlds stay split on purpose, and I'd want that written down so it stops reading like an accident.

Answer those three and I'll write the plan for the chosen direction, then build it.

---

## Appendix — verification log (2026-12-31)

Exact commands run in this checkout, and what they printed. Re-run any of them; nothing here depends on my environment.

```bash
# 1. Backend: dependencies, tests, lint
cd backend && python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt
.venv/bin/python -m pytest -q          # → 31 passed, 1 warning in 10.26s
.venv/bin/ruff check .                 # → Found 24 errors. [*] 5 fixable with `--fix`.
.venv/bin/python -m pytest --collect-only -q   # → 31 tests collected in 0.04s

# 2. Frontend: build budget
cd frontend && npm install && npm run build
# → ✓ 42 modules transformed.
# → dist/index.html                    0.48 kB │ gzip:  0.33 kB
# → dist/assets/index-*.css           32.52 kB │ gzip:  7.84 kB
# → dist/assets/index-*.js           224.38 kB │ gzip: 69.90 kB
# → ✓ built in 1.80s

# 3. Surface area
grep -rn "@router\.\(get\|post\|patch\|put\|delete\)" backend/app/api/v1 | wc -l   # → 50
grep -c "__tablename__" backend/app/models/entities.py                            # → 22
git log --oneline | wc -l                                                         # → 1
du -sh .claude docs frontend/src backend   # → 7.0M · 4.8M · 361K · 453K

# 4. Milestone truth: M5 has no code
grep -rin "pgvector|embedding|semantic|rerank|neo4j|rag" backend/app --include=*.py
# → only allow_storage / PrivateObjectStorage hits. No embeddings, no pgvector, no Neo4j, no RAG.

# 5. Accessibility sweep over frontend/src
grep -rn "focus-visible\|focus:ring\|focus:outline" --include=*.tsx .        # → 0
grep -rn "skip" --include=*.tsx .                                          # → 0
grep -rn "aria-live\|role=\"status\"\|role=\"alert\"" --include=*.tsx .    # → 2
grep -rn "prefers-reduced-motion" .                                        # → 2

# 6. Screenshots are orphaned
grep -rn "screenshots/" README.md docs/*.md                                # → no matches
```

**Mockup integrity** (`docs/product/mockups/library-directions.html`, served with `python3 -m http.server`):

| Check | Result |
|---|---|
| Document | 714 lines / 43 kB, single file, no build step, no external hosts |
| HTML nesting | 0 unclosed tags, 0 mismatched tags (`html.parser` walk) |
| CSS | 184 `{` / 184 `}` — balanced |
| Tabs ↔ panels | 4 `data-target` ⇄ 4 `id` (`today`, `a`, `b`, `c`) — aligned |
| Fonts | `literata.woff2`, `sorts-mill-goudy.woff2`, `league-gothic.woff2` all HTTP 200 via relative paths |

**One caveat I can't verify myself:** there is no browser in this sandbox, so the mockup was checked structurally (nesting, CSS balance, asset resolution, tab wiring) rather than pixel-by-pixel. If anything looks off when you click through, tell me which panel and I'll fix it directly.

**Corrections made after checking:** removed an invalid duplicate `color` declaration in `.shelfrail h6`; restored `frontend/package-lock.json` after `npm install` rewrote it, so the branch diff contains only the two new docs files.
