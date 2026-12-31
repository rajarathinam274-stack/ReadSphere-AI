"""Turn a book's HTML into plain text that keeps its own paragraphs."""

from __future__ import annotations

import re
from html.parser import HTMLParser

HIDDEN = {"script", "style", "head", "svg"}
PARAGRAPHS = set(
    "address article aside blockquote body caption dd div dl dt figcaption figure footer form "
    "h1 h2 h3 h4 h5 h6 header hr li main nav ol p pre section table ul".split()
)
SPACES = " \t\n\r\f"  # what HTML folds together; a no-break space is not one of them


class _TextExtractor(HTMLParser):
    """In HTML a line break in the file is only a space. Paragraphs and <br> are what end a line."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden = 0
        self.preformatted = 0

    def _break(self, ending: str) -> None:
        if self.parts and not self.preformatted:
            self.parts[-1] = self.parts[-1].rstrip(" ")
        self.parts.append(ending)

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag in HIDDEN:
            self.hidden += 1
        elif self.hidden:
            return
        elif tag in PARAGRAPHS:
            self._break("\n\n")
            self.preformatted += tag == "pre"
        elif tag in {"br", "tr"}:
            self._break("\n")
        elif tag in {"td", "th"}:
            self.handle_data(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag in HIDDEN:
            self.hidden = max(0, self.hidden - 1)
        elif not self.hidden and tag in PARAGRAPHS:
            if tag == "pre":
                self.preformatted = max(0, self.preformatted - 1)
            self._break("\n\n")

    def handle_data(self, data: str) -> None:
        if self.hidden:
            return
        if self.preformatted:
            self.parts.append(re.sub(r"\r\n?", "\n", data))
            return
        words = re.sub(f"[{SPACES}]+", " ", data)
        before = next((part for part in reversed(self.parts) if part), "\n")
        if before[-1] in SPACES:
            words = words.lstrip(" ")
        if words:
            self.parts.append(words)


def html_to_text(markup: str) -> str:
    """Return the readable text, with a blank line between paragraphs."""
    parser = _TextExtractor()
    parser.feed(markup)
    parser.close()
    return re.sub(r"\n{3,}", "\n\n", "".join(parser.parts)).strip(SPACES)
