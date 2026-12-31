"""Open Library search, covers, and adding details to the catalogue. No test reaches the network."""

from __future__ import annotations

import os

os.environ.setdefault("SECRET_KEY", "test-secret-key-at-least-32-characters-long")

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1 import open_library as routes
from app.core import rate_limit
from app.core.rate_limit import RateLimiter
from app.database.session import Base, get_db
from app.main import app
from app.models.entities import AuditLog, Author, Book, User
from app.services import open_library

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 100
DUNE = {
    "key": "/works/OL893415W",
    "title": "Dune",
    "author_name": ["Frank Herbert", "Frank Herbert"],
    "first_publish_year": 1965,
    "cover_i": 11481354,
    "language": ["fre", "eng"],
    "ebook_access": "borrowable",
}
HERLAND = {"key": "/works/OL53908W", "title": "Herland", "ebook_access": "public"}
DUNE_WORK = {
    "description": {
        "type": "/type/text",
        "value": "A desert planet.\r\n\r\n----------\r\nAlso in: x",
    },
    "subjects": ["Science fiction", "nyt:list=2011", "Science fiction", "Deserts"],
}


class Upstream:
    """Stands in for Open Library, and remembers what it was asked."""

    def __init__(self) -> None:
        self.asked: list[tuple[str, dict]] = []
        self.answers: dict[str, httpx.Response | Exception] = {
            "/search.json": httpx.Response(200, json={"numFound": 30, "docs": [DUNE, HERLAND]}),
            "/works/OL893415W.json": httpx.Response(200, json=DUNE_WORK),
            "/b/id/11481354-M.jpg": httpx.Response(200, content=JPEG),
        }

    def get(self, url: str, **kwargs) -> httpx.Response:
        self.asked.append((url, kwargs))
        answer = self.answers.get(httpx.URL(url).path, httpx.Response(404))
        if isinstance(answer, Exception):
            raise answer
        return answer


@pytest.fixture()
def upstream(monkeypatch) -> Upstream:
    fake = Upstream()
    monkeypatch.setattr(open_library.httpx, "get", fake.get)
    monkeypatch.setattr(open_library, "SPACING", 0.0)
    monkeypatch.setattr(routes, "_search_limiter", RateLimiter(max_requests=30))
    for kept in (open_library._searches, open_library._seen, open_library._covers):
        kept.clear()
    return fake


@pytest.fixture()
def factory(monkeypatch):
    monkeypatch.setattr(rate_limit, "_auth_limiter", RateLimiter(max_requests=30))
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture()
def client(factory):
    def override():
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = override
    yield TestClient(app)
    app.dependency_overrides.pop(get_db, None)


def sign_in(client: TestClient, factory, name: str, role: str = "reader") -> dict[str, str]:
    who = {"email": f"{name}@example.com", "password": "A-long-Passw0rd!"}
    made = client.post("/api/v1/auth/register", json={**who, "display_name": name})
    assert made.status_code == 201
    with factory() as db:
        user = db.scalar(select(User).where(User.email == who["email"]))
        user.role = role
        db.commit()
    token = client.post("/api/v1/auth/login", json=who).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


SEARCH = "/api/v1/open-library/search"
ADD = "/api/v1/open-library/books"


def test_search_lists_books_and_marks_the_ones_already_here(client, factory, upstream):
    reader = sign_in(client, factory, "ada")
    page = client.get(SEARCH, params={"q": " dune  messiah "}, headers=reader).json()

    assert (page["total"], page["page"], page["has_more"]) == (30, 1, True)
    dune, herland = page["items"]
    assert dune == {
        "id": "OL893415W",
        "title": "Dune",
        "subtitle": None,
        "authors": ["Frank Herbert"],
        "first_published": 1965,
        "cover": 11481354,
        "access": "borrow",
        "book_id": None,
    }
    assert (herland["authors"], herland["cover"], herland["access"]) == ([], None, "free")

    with factory() as db:
        db.add(Book(title="Dune", publication_status="published", open_library_id="OL893415W"))
        db.add(Book(title="Herland", publication_status="draft", open_library_id="OL53908W"))
        db.commit()
    items = client.get(SEARCH, params={"q": "Dune Messiah"}, headers=reader).json()["items"]
    assert items[0]["book_id"] is not None
    assert items[1]["book_id"] is None, "a draft is not shown to readers"
    assert len(upstream.asked) == 1, "the same search is asked of Open Library once"


def test_search_says_nothing_about_the_reader(client, factory, upstream):
    reader = sign_in(client, factory, "grace")
    client.get(SEARCH, params={"q": "dune"}, headers=reader)
    _, sent = upstream.asked[0]
    assert set(sent["headers"]) == {"User-Agent"}
    assert "grace" not in str(sent) and "@" not in sent["headers"]["User-Agent"]


def test_search_needs_an_account_and_real_words(client, factory, upstream):
    assert client.get(SEARCH, params={"q": "dune"}).status_code == 401
    reader = sign_in(client, factory, "alan")
    for q in ("a", "    ", "x" * 201):
        assert client.get(SEARCH, params={"q": q}, headers=reader).status_code == 422
    assert upstream.asked == []


def test_one_reader_cannot_use_up_every_search(client, factory, upstream, monkeypatch):
    monkeypatch.setattr(routes, "_search_limiter", RateLimiter(max_requests=2))
    first, second = sign_in(client, factory, "one"), sign_in(client, factory, "two")
    codes = [client.get(SEARCH, params={"q": "dune"}, headers=first).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    assert client.get(SEARCH, params={"q": "dune"}, headers=second).status_code == 200


@pytest.mark.parametrize(
    ("answer", "words"),
    [
        (httpx.ConnectTimeout("slow"), "did not answer"),
        (httpx.Response(429), "busy"),
        (httpx.Response(503), "not working"),
        (httpx.Response(200, text="<html>"), "could not be read"),
        (httpx.Response(200, json=["odd"]), "could not be read"),
        (httpx.Response(200, json={"docs": None}), "could not be read"),
    ],
)
def test_trouble_at_open_library_is_explained_and_not_remembered(
    client, factory, upstream, answer, words
):
    reader = sign_in(client, factory, "kay")
    good = upstream.answers["/search.json"]
    upstream.answers["/search.json"] = answer
    bad = client.get(SEARCH, params={"q": "dune"}, headers=reader)
    assert bad.status_code == 502 and words in bad.json()["detail"]
    upstream.answers["/search.json"] = good
    assert client.get(SEARCH, params={"q": "dune"}, headers=reader).status_code == 200


def test_records_that_make_no_sense_are_left_out(upstream):
    upstream.answers["/search.json"] = httpx.Response(
        200,
        json={
            "numFound": 5,
            "docs": [
                "odd",
                {"key": "/works/../../x", "title": "Bad key"},
                {"key": "/works/OL1W"},
                {"key": "/works/OL2W", "title": "T" * 400, "cover_i": -1, "language": ["zxx"]},
            ],
        },
    )
    (book,), _ = open_library.search("anything")
    assert (book.id, len(book.title), book.cover, book.language) == ("OL2W", 300, None, "zxx")


def test_requests_are_spaced_out_and_a_long_queue_is_refused(monkeypatch):
    slept: list[float] = []
    monkeypatch.setattr(open_library.time, "sleep", slept.append)
    monkeypatch.setattr(open_library.time, "monotonic", lambda: 100.0)
    turns = open_library._Turns()
    for _ in range(7):
        turns.wait()
    assert slept == [0, 1, 2, 3, 4, 5, 6]
    with pytest.raises(open_library.OpenLibraryError, match="at once"):
        turns.wait()


def test_a_librarian_adds_details_once_and_no_text(client, factory, upstream):
    librarian = sign_in(client, factory, "lib", role="librarian")
    client.get(SEARCH, params={"q": "dune"}, headers=librarian)
    added = client.post(ADD, json={"id": "OL893415W"}, headers=librarian)
    assert added.status_code == 201
    book = added.json()
    assert (book["title"], book["language"]) == ("Dune", "en")
    assert book["description"] == "A desert planet."
    assert book["subjects"] == ["Science fiction", "Deserts"]
    assert [a["name"] for a in book["authors"]] == ["Frank Herbert"]
    assert (book["open_library_id"], book["open_library_cover"]) == ("OL893415W", 11481354)
    assert (book["publication_status"], book["editions"]) == ("published", [])

    again = client.post(ADD, json={"id": "OL893415W"}, headers=librarian)
    assert (again.status_code, again.json()["id"]) == (200, book["id"])
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(Book)) == 1
        assert db.scalar(select(func.count()).select_from(Author)) == 1
        events = db.scalars(select(AuditLog).where(AuditLog.action == "books.create")).all()
        assert [e.resource_id for e in events] == [book["id"]]


def test_adding_a_book_not_searched_for_first(client, factory, upstream):
    librarian = sign_in(client, factory, "lib2", role="librarian")
    assert client.post(ADD, json={"id": "OL893415W"}, headers=librarian).status_code == 201
    assert upstream.asked[0][1]["params"]["q"] == 'key:"/works/OL893415W"'
    assert client.post(ADD, json={"id": "OL999W"}, headers=librarian).status_code == 404


def test_only_librarians_add_and_only_real_ids(client, factory, upstream):
    reader = sign_in(client, factory, "eve")
    assert client.post(ADD, json={"id": "OL893415W"}).status_code == 401
    assert client.post(ADD, json={"id": "OL893415W"}, headers=reader).status_code == 403
    librarian = sign_in(client, factory, "lib3", role="librarian")
    for bad in ("../admin", "OL1M", "OL1W\n", ""):
        assert client.post(ADD, json={"id": bad}, headers=librarian).status_code == 422
    assert upstream.asked == []


def test_covers_are_passed_on_once_and_only_if_pictures(client, upstream):
    url = "/api/v1/open-library/covers/{}"
    first, second = client.get(url.format(11481354)), client.get(url.format(11481354))
    assert first.content == second.content == JPEG
    assert first.headers["content-type"] == "image/jpeg"
    assert first.headers["x-content-type-options"] == "nosniff"
    assert len(upstream.asked) == 1

    upstream.answers["/b/id/5-M.jpg"] = httpx.Response(200, text="<script>alert(1)</script>")
    assert client.get(url.format(5)).status_code == 404
    assert client.get(url.format(6)).status_code == 404
    assert client.get(url.format(0)).status_code == 422


def test_subjects_are_not_repeated():
    given = [
        "Dune (Imaginary place)", "Fiction", "Fiction, science fiction, general",
        "Dune (imaginary place), fiction", "New York Times reviewed", "Science fiction",
        "Science-fiction", "fiction", "அறிவியல் புனைவு",
    ]  # fmt: skip
    assert open_library._subjects(given) == [
        "Dune (Imaginary place)", "Fiction", "New York Times reviewed", "Science fiction",
        "அறிவியல் புனைவு",
    ]  # fmt: skip
