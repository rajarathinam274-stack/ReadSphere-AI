"""Book details and covers from Open Library (https://openlibrary.org).

Only details are fetched. Finding a book there gives this library no right to store or show its
text, so readers are linked to Open Library to read or borrow it.
"""

from __future__ import annotations

import re
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.core.config import get_settings

SITE = "https://openlibrary.org"
COVERS = "https://covers.openlibrary.org"
FIELDS = "key,title,subtitle,author_name,first_publish_year,cover_i,language,ebook_access"
PAGE_SIZE = 12
# Open Library allows one request a second from a client that gives no contact address.
SPACING = 1.0
LONGEST_QUEUE = 6.0
LARGEST_COVER = 2 * 1024 * 1024
WORK_ID = re.compile(r"OL\d{1,12}W")

# Open Library names languages by three letters; the catalogue uses two where there are two.
LANGUAGES = {
    "ara": "ar", "ben": "bn", "chi": "zh", "dut": "nl", "eng": "en", "fre": "fr", "ger": "de",
    "guj": "gu", "hin": "hi", "ita": "it", "jpn": "ja", "kan": "kn", "kor": "ko", "mal": "ml",
    "mar": "mr", "pan": "pa", "pol": "pl", "por": "pt", "rus": "ru", "san": "sa", "spa": "es",
    "swe": "sv", "tam": "ta", "tel": "te", "tur": "tr", "urd": "ur",
}  # fmt: skip
ACCESS = {"public": "free", "borrowable": "borrow"}


class OpenLibraryError(RuntimeError):
    """Open Library could not be reached or gave an answer that makes no sense."""


class NotInOpenLibrary(OpenLibraryError):
    """Open Library answered, and has no such record."""


@dataclass(frozen=True)
class FoundBook:
    id: str
    title: str
    subtitle: str | None
    authors: list[str]
    first_published: int | None
    cover: int | None
    language: str
    access: str  # "free", "borrow" or "none"


@dataclass(frozen=True)
class BookDetails:
    description: str | None
    subjects: list[str]


@dataclass
class _Cache:
    """Keeps recent answers, so that paging back and forth asks Open Library once."""

    seconds: float
    most: int
    _kept: OrderedDict[Any, tuple[float, Any]] = field(default_factory=OrderedDict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def get(self, key: Any, fetch: Callable[[], Any]) -> Any:
        with self._lock:
            kept = self._kept.get(key)
            if kept and time.monotonic() - kept[0] < self.seconds:
                self._kept.move_to_end(key)
                return kept[1]
        value = fetch()
        with self._lock:
            self._kept[key] = (time.monotonic(), value)
            self._kept.move_to_end(key)
            while len(self._kept) > self.most:
                self._kept.popitem(last=False)
        return value

    def clear(self) -> None:
        with self._lock:
            self._kept.clear()


class _Turns:
    """Spaces requests out, and refuses rather than keep a reader waiting in a long queue."""

    def __init__(self) -> None:
        self._next = 0.0
        self._lock = threading.Lock()

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            start = max(now, self._next)
            if start - now > LONGEST_QUEUE:
                raise OpenLibraryError("Many people are searching at once. Try again in a moment.")
            self._next = start + SPACING
        time.sleep(start - now)


_turns = _Turns()
_searches = _Cache(seconds=600, most=300)
_seen = _Cache(seconds=3600, most=3000)  # each book found, so that adding it need not search again
_covers = _Cache(seconds=86_400, most=300)


def _get(url: str, params: dict[str, Any] | None = None) -> httpx.Response:
    headers = {"User-Agent": get_settings().open_library_user_agent}
    try:
        response = httpx.get(
            url, params=params, headers=headers, timeout=10, follow_redirects=True
        )
    except httpx.HTTPError as exc:
        raise OpenLibraryError("Open Library did not answer. Try again in a moment.") from exc
    if response.status_code == 404:
        raise NotInOpenLibrary("Open Library has no such record.")
    if response.status_code == 429:
        raise OpenLibraryError("Open Library is busy. Try again in a minute.")
    if response.status_code != 200:
        raise OpenLibraryError("Open Library is not working at the moment. Try again later.")
    return response


def _get_json(url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    _turns.wait()
    try:
        body = _get(url, params).json()
    except ValueError as exc:
        raise OpenLibraryError("Open Library gave an answer that could not be read.") from exc
    if not isinstance(body, dict):
        raise OpenLibraryError("Open Library gave an answer that could not be read.")
    return body


def _text(value: Any, longest: int) -> str | None:
    """Tidied text, or None. Longer text is cut between words."""
    if not isinstance(value, str):
        return None
    text = " ".join(value.split())
    if len(text) > longest:
        text = text[: longest - 1].rsplit(" ", 1)[0] + "…"
    return text or None


def _strings(value: Any) -> list[str]:
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []


def _language(codes: list[str]) -> str:
    # The list covers every translation. The record's own title is usually the English one.
    code = "eng" if "eng" in codes or not codes else codes[0]
    return LANGUAGES.get(code, code[:16].lower())


def _found(doc: Any) -> FoundBook | None:
    if not isinstance(doc, dict):
        return None
    work = WORK_ID.fullmatch(str(doc.get("key", "")).removeprefix("/works/"))
    title = _text(doc.get("title"), 300)
    if not work or not title:
        return None
    cover, year = doc.get("cover_i"), doc.get("first_publish_year")
    names = [_text(name, 200) for name in _strings(doc.get("author_name"))]
    return FoundBook(
        id=work.group(),
        title=title,
        subtitle=_text(doc.get("subtitle"), 300),
        authors=list(dict.fromkeys(name for name in names if name))[:5],
        first_published=year if isinstance(year, int) else None,
        cover=cover if isinstance(cover, int) and cover > 0 else None,
        language=_language(_strings(doc.get("language"))),
        access=ACCESS.get(str(doc.get("ebook_access")), "none"),
    )


def search(query: str, page: int = 1) -> tuple[list[FoundBook], int]:
    """One page of matching books, and how many there are in all."""
    words = " ".join(query.split())

    def fetch() -> tuple[list[FoundBook], int]:
        body = _get_json(
            f"{SITE}/search.json",
            {"q": words, "fields": FIELDS, "limit": PAGE_SIZE, "page": page},
        )
        docs = body.get("docs")
        total = body.get("numFound", body.get("num_found"))
        if not isinstance(docs, list) or not isinstance(total, int):
            raise OpenLibraryError("Open Library gave an answer that could not be read.")
        books = [book for book in map(_found, docs) if book]
        for book in books:
            _seen.get(book.id, lambda book=book: book)
        return books, total

    return _searches.get((words.lower(), page), fetch)


def find(work_id: str) -> FoundBook:
    def fetch() -> FoundBook:
        books, _ = search(f'key:"/works/{work_id}"')
        for book in books:
            if book.id == work_id:
                return book
        raise NotInOpenLibrary("Open Library has no such book.")

    return _seen.get(work_id, fetch)


def details(work_id: str) -> BookDetails:
    body = _get_json(f"{SITE}/works/{work_id}.json")
    description = body.get("description")
    if isinstance(description, dict):
        description = description.get("value")
    if isinstance(description, str):
        # Many end with a rule and links to other records, or a note of where the text came from.
        description = re.split(r"\n\s*-{4,}|\(\[source\]", description, flags=re.IGNORECASE)[0]
    return BookDetails(
        description=_text(description, 2000), subjects=_subjects(_strings(body.get("subjects")))
    )


def _subjects(given: list[str]) -> list[str]:
    """The first few plain subjects, each once."""
    kept: dict[str, str] = {}
    for subject in (" ".join(s.split()) for s in given):
        # Some are codes, such as "nyt:hardcover-fiction=2011", or shop categories that repeat the
        # others, such as "Fiction, science fiction, general".
        if 0 < len(subject) <= 60 and not re.search(r"[:=,]", subject):
            # "Science fiction" and "Science-fiction" are one subject.
            kept.setdefault(re.sub(r"[\W_]+", "", subject).casefold() or subject, subject)
    return list(kept.values())[:8]


def cover(cover_id: int) -> bytes:
    """A cover as a JPEG, about 180 pixels wide."""

    def fetch() -> bytes:
        response = _get(f"{COVERS}/b/id/{cover_id}-M.jpg", {"default": "false"})
        # Checked by its first bytes, because it is passed on to browsers from this site.
        image = response.content
        if not image.startswith(b"\xff\xd8\xff") or len(image) > LARGEST_COVER:
            raise NotInOpenLibrary("Open Library has no such cover.")
        return image

    return _covers.get(cover_id, fetch)
