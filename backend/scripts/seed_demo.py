"""Seed a demo library so a fresh checkout shows something worth reading.

Rights-aware by construction: every book gets a content-rights record with documented
evidence, which is then verified before any chapter text is attached. That is the same
path a librarian takes through the API — this script just walks it in bulk.

    cd backend
    alembic upgrade head                       # tables first
    python scripts/seed_demo.py                # idempotent: skips if the catalogue has books
    python scripts/seed_demo.py --force        # wipe demo rows first, then re-seed
    python scripts/seed_demo.py --base-url http://localhost:8000/api/v1   # against a running server

Demo accounts (password for both: ReadSphere123):
    librarian@readsphere.app   role: librarian  — can create books, rights and chapters
    reader@readsphere.app      role: reader     — can read, highlight, bookmark, annotate
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

LIBRARIAN = ("librarian@readsphere.app", "ReadSphere123", "Sample Librarian")
READER = ("reader@readsphere.app", "ReadSphere123", "Sample Reader")

SOURCE = "ReadSphere Sample Texts"
LICENCE = "CC BY 4.0 (original sample text)"
JURISDICTION = "IN"
EVIDENCE = "Original text written for ReadSphere AI demo data; author grants full storage, display and annotation rights."
ATTRIBUTION = "© ReadSphere AI sample texts, CC BY 4.0"

# --------------------------------------------------------------------------------------
# Demo corpus. Short original chapters, long enough to read, short enough to seed quickly.
# --------------------------------------------------------------------------------------

BOOKS: list[dict] = [
    {
        "title": "Foundations of Information Retrieval",
        "subtitle": "Indexes, ranking and evaluation",
        "description": "A sample introduction to inverted indexes, ranking functions and semantic search over a digital library.",
        "subjects": ["computing", "information retrieval", "search"],
        "chapters": [
            (
                "Building an Inverted Index",
                """A search engine begins with a question no reader would ask: how do you find a word in a
million documents without reading a million documents? The answer is to pay the cost once, at
ingestion, instead of on every query.

An inverted index is a map from a term to the list of places that term appears. The forward
direction is what you already have: a document, and the words inside it. The inverted direction
is what makes search possible: a word, and the documents that contain it. Building the index is
mostly a matter of walking each document once, splitting its text into terms, normalising those
terms — lowercasing, stemming, dropping stop words — and appending the document identifier to a
posting list for each one.

Two small decisions carry a surprising amount of weight. The first is what counts as a term:
"Libraries" and "library" should collide, but "library" and "librarian" probably should not, and
a language like Tamil or German will force the question (and its answers) to be different from
English. The second is where to store positions rather than mere presence. Positions let you
answer phrase queries and proximity queries, and they cost roughly one integer per term
occurrence — cheap in a book, expensive across a million of them.

The structure most systems reach for is a single sorted vocabulary with compressed posting
lists behind it. Sorted order allows binary search or, better, a skip list or a frontier-based
intersection that walks two lists at once. Compression matters because the lists dominate the
index size, and delta encoding exploits their best property: postings are increasing, so you
store gaps, and the gaps are usually tiny numbers that fit in a few bits.

What the index does not solve is meaning. An index will confidently tell you that no document
contains "how machines learn without being told", even though a chapter about unsupervised
learning is sitting on the shelf. That gap is what embeddings were invented for, and the
hybrid systems of the last decade keep both: lexical retrieval for precision and exactness,
dense retrieval for recall and intent.""",
            ),
            (
                "Ranking Functions",
                """An index answers "which documents mention this word". Ranking answers the harder
question: which of them should a reader see first.

The classical answer is TF-IDF. Term frequency says a document that uses a word often is more
about that word; inverse document frequency says a word that appears in almost every document
tells you almost nothing. Multiply the two and you get a number that is high for documents
where a rare word repeats. It is crude, it is sixty years old, and it is still a respectable
baseline.

BM25 refines TF-IDF with two corrections that both matter. The first saturates term frequency:
the tenth occurrence of a word adds far less than the second, because after a point repetition
is style, not subject. The second normalises for document length, so a long document does not
win merely by containing more of everything — with a tunable parameter deciding how much length
should count against a document.

Both functions are computed per term and then combined. Here a subtlety appears that naive
implementations get wrong: summing scores across query terms quietly rewards documents that
merely repeat one query word. Reranking the top candidates with a cross-encoder — a model that
reads query and passage together rather than comparing independent vectors — buys a large
precision gain for a small cost, because it only ever runs on a few dozen candidates.

Evaluation is where ranking becomes an engineering discipline rather than a taste. Recall at k
asks whether the right document appeared at all; mean reciprocal rank asks how high; normalised
discounted cumulative gain asks whether the ordering of the whole result page is sensible. A
system that is excellent on one can be poor on another, which is why a single number is a
dangerous thing to optimise. The honest approach is to fix a small evaluation set before
tuning, and to report the numbers you did not like alongside the ones you did.""",
            ),
            (
                "Retrieval That Respects Rights",
                """A digital library differs from a search engine in one unglamorous way: not everything
indexed may be shown to everyone who searches for it.

The usual design puts access control at the edge — filter the results after ranking. That is
also the usual source of leaks, because the unranked candidate list is where restricted text
escapes into caches, logs and evaluation sets. Filtering before ranking, on the other hand,
risks returning an empty page when the only good answer is one you cannot serve, with no
explanation for the reader.

The compromise that holds up in practice is filtering at the level of the retrieval query, and
carrying the reason with each result. Every chunk travels with the identifiers of its edition,
its book and its rights record; the query joins against the rights table so that a passage
whose licence forbids display never becomes a candidate at all. What comes back is not only
"these are your results" but "these are the results you are entitled to see, and here is the
evidence" — a licence name, a jurisdiction, a verification date.

That last part is not decoration. A library that can show a reader why a book is unavailable —
expired licence, pending evidence, regional restriction — turns a dead end into an explanation,
and turns an explanation into trust. It also gives the librarian a queue: the titles readers
asked for and the rights that have not yet been cleared.

None of this makes retrieval slower in any way that matters. One extra join against a small
table is cheap next to the cost of ranking a thousand passages. The expensive part is
institutional, not computational: it is the work of establishing, recording and periodically
re-checking what you are allowed to do with a text. Software can only make that work visible,
auditable and hard to skip.""",
            ),
        ],
    },
    {
        "title": "Distributed Systems in Plain Words",
        "subtitle": "Agreement, failure and recovery",
        "description": "How independent machines agree, fail and recover. A short sample text on consensus and replication.",
        "subjects": ["computing", "distributed systems"],
        "chapters": [
            (
                "Why Agreement Is Hard",
                """Two computers can keep a copy of the same fact easily, as long as nothing goes wrong.
The whole discipline exists because things go wrong in ways that look identical from the
outside: a machine that has crashed and a machine whose messages are delayed both appear as
silence.

Silence is the central difficulty. You cannot distinguish "dead" from "slow", so any rule of
the form "if you have not heard from your partner, do X" is a bet on a timeout. Choose a short
timeout and you will declare healthy machines dead, splitting a working system in two. Choose a
long one and readers wait through a fault that a faster reaction would have hidden. There is no
timeout that is correct; there is only a timeout that is appropriate for a system's network and
its patience.

The second difficulty is that "the same fact" is rarely a single value. Replicas must agree on
an ordering — which write happened first — because otherwise two nodes will apply two changes
in different orders and end up with different libraries. Ordering without a shared clock means
you need either a leader who assigns order, or a protocol where a majority agrees on it.

The third difficulty is the one people forget: partial failure is normal and total failure is
easy. Thirty machines that fail independently will produce a failure somewhere most days. A
system designed so that any single failure is a non-event is doing the real work; a system that
merely survives total failure is usually just restarting.

The practical consequence is that distributed systems are designed around invariants that
survive confusion. "At most one leader per term." "A committed write is never lost." "A reader
never sees a value that was never written." These survive because they are enforced by counting
majorities rather than by trusting any single machine to be honest about itself.""",
            ),
            (
                "Replication and Consensus",
                """Replication has two shapes, and the difference is a promise. Primary-backup copies a
leader's log to followers; readers may be served from the leader, or from followers who might
be behind. Consensus-based replication goes further and promises that a write acknowledged to
a client will survive the loss of any minority of nodes.

The core of most consensus implementations is a leader elected by majority, a log appended in a
single order, and a rule that a follower accepts a leader's entries only if that leader's log is
at least as complete as its own. Elections are decided by votes, votes are decided by log
completeness, and completeness is decided by counting — never by wall-clock time.

This is why the standard algorithm is described as "understandable", which is a modest goal
worth respecting. It is not simple; it is merely rigorous. Every safety property has a reason
tied to a majority intersection, and the reason is checkable.

Replication gives you durability and availability, but it does not give you speed for free. A
write acknowledged by a majority costs at least one network round trip more than a write
acknowledged by one machine. Systems that promise both durability and low latency do so by
having a leader close to the writers, by batching, and by pipelining — not by magic.

Choosing between the two shapes is a product decision disguised as an infrastructure one. If a
lost annotation is an inconvenience, primary-backup with fast failover is fine. If a lost
reading position means a reader cannot find their place in a book, the promise is worth the
round trip. Writing that sentence down — what a lost write costs a person — is the cheapest
availability decision a team will ever make.""",
            ),
        ],
    },
    {
        "title": "A Gentle Course in Probability",
        "subtitle": "Randomness without tears",
        "description": "Random variables, expectation and Bayesian reasoning, explained through everyday examples.",
        "subjects": ["mathematics", "probability", "statistics"],
        "chapters": [
            (
                "Random Variables",
                """A random variable is not a variable and it is not random. It is a function that attaches
a number to each possible outcome, so that you can do arithmetic on uncertainty.

Roll two dice and the sum is a random variable. The outcomes are thirty-six equally likely
pairs; the number is their total. Once you see it that way, two questions become separate:
what can happen, and how likely is each — the distribution — and what happens on average, and
how far from average, which are the summary numbers.

The distribution of a sum is not the sum of the distributions, and understanding why is most of
the intuition worth having. Two dice produce a triangular shapethe middle values are common and
the extremes rare, because there are more ways to make seven than to make two. Independence is
what makes that shape computable: with independent dice you can multiply probabilities. Without
independence you cannot, and pretending otherwise is the single most common error in applied
statistics.

Variance measures spread and is deliberately squared so that directions do not cancel. Its
square root, the standard deviation, is in the same units as the thing being measured, which is
why people quote it. Two measurements with the same mean and wildly different standard
deviations are not the same measurement, and any system that reports an average without a
spread is hiding the interesting part.

The useful habit is to ask of any number: what is the distribution behind this? A mean reading
time of twelve minutes tells you nothing about whether most readers finish in twelve minutes or
half finish in two and half never open the book. The average of a bimodal thing is a value no
one experiences.""",
            ),
            (
                "Expectation and Bayes' Rule",
                """Expectation is the average over the distribution, weighted by probability. It is the
number you would converge on if you repeated the experiment forever, and it is often the wrong
number to plan with: a lottery ticket's expectation can be positive while nearly every ticket
loses.

Bayes' rule is the arithmetic of updating belief. Start with a prior, see evidence, end with a
posterior. Written down, it is three lines of algebra. Used honestly, it is a discipline about
what you believed before you looked, and it is the difference between a test that is useful and
a test that merely sounds authoritative.

The famous base-rate example is worth restating because it is not a trick. A test for a rare
condition, 99% sensitive and 99% specific, applied to a population where one person in ten
thousand has the condition, will produce about a hundred false positives for every true one. A
positive result raises the probability from 0.01% to roughly 1%. The test is genuinely
informative — the probability increased a hundredfold — and the answer is still almost
certainly no.

This is why "the model said so" is not a justification. A retrieval system that reports a
confident match is reporting a likelihood, not a posterior; the prior is what fraction of the
library is actually about the topic. Systems that expose both — here is my evidence, here is
how strong it is, here is what I assumed — let a reader do the last multiplication themselves.

The other quiet lesson of Bayes is that evidence which is likely under both hypotheses moves
nothing. A passage that would appear in any book about the subject is no evidence at all about
which book is the right one. Distinguishing discriminating evidence from merely relevant
evidence is the whole art.""",
            ),
        ],
    },
    {
        "title": "Cells, Genes and Ecosystems",
        "subtitle": "Scales of life",
        "description": "A sample tour of the life sciences, from gene expression to the balance of a woodland.",
        "subjects": ["life sciences", "biology"],
        "chapters": [
            (
                "The Cell as a Factory With No Foreman",
                """A cell contains thousands of simultaneous reactions, no central controller and no
blueprint on the wall. What it has instead is local rules that add up to global behaviour.

Genes are transcribed into RNA when proteins bind nearby DNA sequences, and those proteins are
themselves the products of other genes. The result is a network with feedback: a gene's product
can increase or decrease its own transcription. Negative feedback produces stability — the
thermostat of the cell — and positive feedback produces decisions, the point of no return where
a cell commits to becoming one kind of tissue rather than another.

Housekeeping genes are expressed constantly because their products are needed constantly.
Others are expressed in bursts, in response to signals, at particular points in a cell's life.
This is why measuring "gene expression" without saying when, where and in which cell type is
close to meaningless — the same genome producing different cells is the central fact of
developmental biology, not an exception to it.

Energy is the constraint that shapes everything else. Reactions that would be favourable in a
test tube may never happen in a cell because they are too slow, or because the products diffuse
away first. Enzymes exist to lower the barrier, and membranes exist to keep concentrations
different on two sides — a cell is, in a real sense, a machine for maintaining gradients.

The systems view pays off in medicine. A drug that blocks one protein in a network often has
effects elsewhere, because the network routes around the block or because the protein had more
than one job. Thinking in terms of the network rather than the target is why modern drug
discovery spends so much effort on off-target effects and dose-response curves.""",
            ),
            (
                "Ecosystems as Loops, Not Ladders",
                """The food chain diagram is a useful lie. Energy flows up and matter goes round, and the
difference between those two facts explains most of what ecosystems do.

Energy is lost at every step — roughly nine tenths of it, as heat and as the work of staying
alive — which is why food chains are short and why there are far more plants than predators.
Matter, by contrast, is recycled: the carbon in a leaf becomes the carbon in a caterpillar,
then in a bird, then in the soil, then in another leaf.

Because energy is lost, an ecosystem has a budget. Change the amount of sunlight captured, or
the fraction of primary production that herbivores eat, and the effects travel upward with
diminishing but real force. Remove a predator and herbivore numbers can rise until the plants
they depend on are exhausted, at which point the herbivores crash — the classic trophic
cascade, observed often enough to be a prediction rather than a curiosity.

Diversity stabilises in a specific, limited sense: more species mean more alternative pathways
for matter and energy, so a disturbance that removes one is less likely to remove a function.
It does not make an ecosystem invulnerable, and the stability is not uniform — some systems
flip abruptly between states once a threshold is crossed, with the flip being hard to reverse
because the new state reinforces itself.

That threshold behaviour is the part that resists intuition. A lake does not become eutrophic
gradually and neither does a woodland become grassland: they hold their shape, absorb pressure,
and then reorganise. Managing such systems means managing distance from a threshold you often
cannot measure directly — which is why the sensible policy is a margin, not a maximum yield.""",
            ),
        ],
    },
    {
        "title": "How Markets Find a Price",
        "subtitle": "Supply, demand and monetary policy",
        "description": "Supply, demand and monetary policy in a compact sample introduction to economics.",
        "subjects": ["economics"],
        "chapters": [
            (
                "Where Prices Come From",
                """A price is not a number someone chose. It is a summary of a disagreement that has been
resolved for the moment: buyers who would pay more, sellers who would accept less, and the
point where the two lists overlap.

Demand curves slope downward because of two different effects. Substitution: at a higher price,
some buyers switch to something else. Income: at a higher price, the same budget buys less.
Supply curves slope upward in the short run because capacity is fixed and the next unit is
produced by the least efficient method still worth using.

The intersection is an equilibrium only in the sense that it is where the plans are consistent.
It is not a destination the market travels to calmly; prices overshoot, undershoot and get stuck
because information travels unevenly and because some prices are costly to change. Menu costs and
long contracts make sticky prices normal rather than exceptional, which is exactly why the
short-run and long-run responses differ.

Elasticity is the number that tells you who bears a tax, a shortage or a boom. If demand is
inelastic — insulin, petrol, a textbook a course requires — the burden falls on buyers. If
supply is inelastic — land, a licence, a tenured specialist — the burden falls on the other
side. This single idea explains most of what looks like unfairness in price changes: it is not
the seller's greed, it is the shape of the curves.

The picture gets more interesting when prices carry information nobody intended to broadcast.
Hayek's insight was that the price of tin is a compressed signal of thousands of decisions by
strangers, and that a central planner would need to gather all of them to do what the price does
for free. The counterpoint is that the signal can be wrong — bubbles, panics, manipulated
markets — and that the people best placed to profit from a wrong signal are not always the ones
who correct it.""",
            ),
            (
                "Central Banks and the Cost of Money",
                """A central bank does not set prices. It sets the price of the shortest-term money, and
tries to influence everything downstream of that.

Raising the policy rate makes borrowing dearer, which cools investment and consumption, which
slows price growth — with a lag measured in quarters, not days. The lag is the whole difficulty.
By the time the effect arrives, the economy has moved on, so policy is always being judged on a
situation that no longer exists, and the temptation to over-correct is permanent.

Inflation targeting is an attempt to solve this by managing expectations rather than only
quantities. If people believe the bank will keep inflation near two percent, they set wages and
prices in that belief, and the belief becomes partly self-fulfilling. Credibility, in this
framework, is not a virtue but an input to the model.

The cost of money also shapes what counts as a good investment. At low rates, distant cash
flows look valuable, so long projects and speculative ventures are financed. At high rates,
near-term returns dominate and long projects stall — which is why the composition of investment
changes with the rate even when the total does not.

For a small open economy the exchange rate and the interest rate pull against each other. Cutting
rates to stimulate can weaken the currency and import inflation; defending the currency can
require rates that choke domestic demand. There is no setting that satisfies both, and the choice
between them is a political decision wearing a technical costume.""",
            ),
        ],
    },
    {
        "title": "Learning That Lasts",
        "subtitle": "Retrieval practice, spacing and feedback",
        "description": "Retrieval practice, spacing and feedback: a sample text on the science of studying well.",
        "subjects": ["education", "learning science", "cognitive science"],
        "chapters": [
            (
                "Why Rereading Feels Like Learning",
                """Rereading a chapter produces a warm feeling of familiarity. That feeling is real, and it
is not knowledge.

The cognitive explanation is that fluency is easy to mistake for mastery. Text you have just
read is processed more quickly, and your mind reads that ease as understanding. Test yourself
instead and the same material feels harder, and you remember more of it a week later. This is
the most robustly replicated result in the field, and it is also the one students disbelieve
most often.

The mechanism is retrieval itself. Recalling something strengthens the path back to it, and it
also reveals which parts are missing — a diagnostic that rereading cannot provide, because
rereading shows you the whole page and lets you skip the gaps. Every successful recall is a
rep, and the reps that feel hardest, where the answer does not come immediately, are the ones
that produce the largest gain.

Two consequences follow for any learning tool. First, the interface should make retrieving easy
to do and hard to avoid: a question before the passage, a blank page before the answer, a review
queue that appears before the feeling of familiarity fades. Second, it should never reward mere
viewing. If a progress bar advances for scrolling, it is measuring the wrong thing and teaching
the reader to optimise for it.

The uncomfortable corollary is that good learning feels worse than bad learning in the moment.
An app that leaves you comfortable has probably arranged the material to feel fluent. An app that
asks you to produce the answer before showing it is the one that will still be there in a month.""",
            ),
            (
                "Spacing, Interleaving and the Shape of Forgetting",
                """Forgetting is not a failure of memory; it is the condition under which memory becomes
durable. Each time you retrieve something after it has begun to fade, you slow the fade.

Spacing exploits that. Reviewing after a day, then three, then a week, produces far more durable
retention than the same total time spent in one session, despite the second being the way almost
everyone studies. The practical question is scheduling: when is the next review due? Simple
rules — multiplying the interval by a factor after a success, resetting after a failure — get
most of the benefit of elaborate models, and are transparent enough that a learner can inspect
why a card appeared today.

Interleaving mixes different problem types in one session rather than blocking them. It feels
worse and performs slightly worse during practice, then substantially better on a test, because
it trains the step that is actually hard: deciding which method the problem calls for. Blocked
practice trains execution while removing the need to choose, which is why it flatters the
practiser.

Feedback should be immediate, specific and about the process rather than the person. "You reversed
the cause and the effect" is useful; "yes" and "no" are not, and "you're good at this" is
actively harmful because it teaches a fixed story about ability. Explanation after an error is
worth more than explanation before an attempt, because it lands on a gap the learner has just
felt.

None of this depends on technology. It depends on a system that remembers what you got wrong,
brings it back at the right time, and asks again.""",
            ),
        ],
    },
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed the ReadSphere demo library.")
    parser.add_argument("--force", action="store_true", help="re-seed demo books even if the catalogue is not empty")
    parser.add_argument("--base-url", default=None, help="e.g. http://localhost:8000/api/v1 (default: in-process app)")
    args = parser.parse_args()

    if args.base_url:
        import httpx

        client = httpx.Client(base_url=args.base_url, timeout=30)
        promote = None
    else:
        from fastapi.testclient import TestClient

        from app.main import create_app

        client = TestClient(create_app())
        promote = "local-session"

    # The in-process app mounts everything under /api/v1; --base-url already includes it.
    prefix = "" if args.base_url else "/api/v1"

    def url(path: str) -> str:
        return f"{prefix}{path}"

    def post(path: str, **kwargs):
        res = client.post(url(path), **kwargs)
        if res.status_code not in (200, 201):
            raise SystemExit(f"POST {path} failed [{res.status_code}]: {res.text}")
        return res.json() if res.content else {}

    def patch(path: str, **kwargs):
        res = client.patch(url(path), **kwargs)
        if res.status_code not in (200, 201):
            raise SystemExit(f"PATCH {path} failed [{res.status_code}]: {res.text}")
        return res.json() if res.content else {}

    def get(path: str, **kwargs):
        res = client.get(url(path), **kwargs)
        if res.status_code not in (200, 201):
            raise SystemExit(f"GET {path} failed [{res.status_code}]: {res.text}")
        return res.json()

    # ---- accounts -------------------------------------------------------------
    for email, password, name in (LIBRARIAN, READER):
        res = client.post(url("/auth/register"), json={"email": email, "display_name": name, "password": password})
        if res.status_code == 201:
            print(f"  created account {email}")
        elif res.status_code in (400, 409, 422):
            print(f"  account {email} already exists")
        else:
            raise SystemExit(f"register {email} failed [{res.status_code}]: {res.text}")

    # Promote the librarian directly: the API deliberately has no self-promotion path.
    if promote:
        from sqlalchemy import select

        from app.database.session import get_session_factory
        from app.models.entities import User

        session = get_session_factory()()
        row = session.scalar(select(User).where(User.email == LIBRARIAN[0]))
        if row and row.role != "librarian":
            row.role = "librarian"
            session.commit()
            print("  promoted librarian@readsphere.app to role 'librarian'")
        session.close()
    else:
        print("  note: --base-url mode cannot promote roles; run scripts/promote_librarian.py first")

    token = post("/auth/login", json={"email": LIBRARIAN[0], "password": LIBRARIAN[1]})["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # ---- catalogue ------------------------------------------------------------
    existing = get("/books", params={"limit": 1}, headers=headers)
    if existing["total"] and not args.force:
        print(f"\nCatalogue already has {existing['total']} book(s) — nothing to do. Use --force to re-seed.")
        print("Demo sign-in:", LIBRARIAN[0], "/", LIBRARIAN[1])
        return 0

    print()
    for book in BOOKS:
        created = post(
            "/books",
            headers=headers,
            json={
                "title": book["title"],
                "subtitle": book["subtitle"],
                "description": book["description"],
                "language": "en",
                "subjects": book["subjects"],
                "publication_status": "published",
                "authors": [{"name": "ReadSphere Sample Texts"}],
            },
        )
        rights = post(
            "/content-rights",
            headers=headers,
            json={
                "source_name": SOURCE,
                "licence_name": LICENCE,
                "jurisdiction": JURISDICTION,
                "evidence_notes": EVIDENCE,
                "attribution_text": ATTRIBUTION,
                "allow_metadata": True,
                "allow_storage": True,
                "allow_local_processing": True,
                "allow_display": True,
            },
        )
        patch(f"/content-rights/{rights['id']}", headers=headers, json={"verification_status": "verified"})
        edition = post(
            f"/books/{created['id']}/editions",
            headers=headers,
            json={
                "rights_id": rights["id"],
                "edition_label": "ReadSphere edition",
                "format_type": "epub",
                "publisher": "ReadSphere AI",
            },
        )
        for index, (title, text) in enumerate(book["chapters"], start=1):
            post(
                f"/editions/{edition['id']}/chapters",
                headers=headers,
                json={
                    "chapter_number": index,
                    "title": title,
                    "content_text": " ".join(text.split()),
                },
            )
        print(f"  seeded “{book['title']}” — {len(book['chapters'])} chapters")

    total = get("/books", params={"limit": 1}, headers=headers)["total"]
    print(f"\nDone. {total} books in the catalogue.")
    print(f"  librarian: {LIBRARIAN[0]} / {LIBRARIAN[1]}  (create books, rights, chapters)")
    print(f"  reader   : {READER[0]} / {READER[1]}  (read, highlight, bookmark, annotate)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
