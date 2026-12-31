"""Both EPUB importers keep a book's own paragraphs and line breaks."""

import io
import zipfile

import pytest

from app.services.epub import parse_epub
from app.services.parsers import extract_epub_chapters


def book(body: str) -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr(
            "META-INF/container.xml",
            '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
            '<rootfiles><rootfile full-path="book.opf" media-type="application/oebps-package+xml"/>'
            "</rootfiles></container>",
        )
        z.writestr(
            "book.opf",
            '<package version="3.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="i">'
            '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
            '<dc:identifier id="i">x</dc:identifier>'
            "<dc:title>Book</dc:title><dc:language>en</dc:language></metadata>"
            '<manifest><item id="c" href="c.xhtml" media-type="application/xhtml+xml"/></manifest>'
            '<spine><itemref idref="c"/></spine></package>',
        )
        z.writestr(
            "c.xhtml",
            '<html xmlns="http://www.w3.org/1999/xhtml"><head><title>Hidden</title></head>'
            f"<body>{body}</body></html>",
        )
    return output.getvalue()


def imported(data: bytes) -> str:
    return parse_epub(data)[0][1]


def uploaded(data: bytes) -> str:
    return extract_epub_chapters(data)[0][0].content_text


@pytest.mark.parametrize("read", [imported, uploaded])
@pytest.mark.parametrize(
    ("body", "expected"),
    [
        pytest.param(
            "<p>One sentence that\n    the file wraps\r\nover lines.</p>\n<p>Next.</p>",
            "One sentence that the file wraps over lines.\n\nNext.",
            id="wrapped lines stay one paragraph",
        ),
        pytest.param(
            "<p>One.</p><p>Two.</p>", "One.\n\nTwo.", id="paragraphs without space between"
        ),
        pytest.param(
            "<p>A <em>very</em> <b>fine</b>\n<i>day</i>, she said.</p>",
            "A very fine day, she said.",
            id="emphasis does not break the line",
        ),
        pytest.param(
            "<p>First line,<br/>\n  second line.</p><p>Next verse.</p>",
            "First line,\nsecond line.\n\nNext verse.",
            id="verse keeps its lines",
        ),
        pytest.param("<p>One.<br/><br/>Two.</p>", "One.\n\nTwo.", id="double break is a paragraph"),
        pytest.param(
            "<div><h4>Part</h4><blockquote><p>Quoted.</p></blockquote><ul><li>a</li><li>b</li></ul></div>",
            "Part\n\nQuoted.\n\na\n\nb",
            id="nested blocks",
        ),
        pytest.param(
            "<table><tr><td>Year</td><td>Price</td></tr><tr><td>1901</td><td>2d</td></tr></table>",
            "Year Price\n1901 2d",
            id="table cells do not run together",
        ),
        pytest.param(
            "<pre>if x:\n    go()\n</pre><p>Then.</p>",
            "if x:\n    go()\n\nThen.",
            id="code keeps its shape",
        ),
        pytest.param("<p>10&#160;km &amp; more</p>", "10\u00a0km & more", id="entities"),
        pytest.param(
            "<p>Seen.</p><script>x()</script><style>p{}</style>",
            "Seen.",
            id="nothing hidden is read",
        ),
    ],
)
def test_text_keeps_the_books_paragraphs(read, body: str, expected: str) -> None:
    assert read(book(body)) == expected


def test_wrapped_heading_gives_a_one_line_title() -> None:
    data = book("<h1>The Long\n   Road</h1><p>Text.</p>")
    assert parse_epub(data)[0] == ("The Long Road", "The Long Road\n\nText.")
