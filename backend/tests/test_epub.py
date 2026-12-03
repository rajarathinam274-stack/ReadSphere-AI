"""EPUB import validation and rights enforcement."""

import io
import zipfile

import pytest

from app.services.epub import EpubError, parse_epub
from tests import test_reader_m2


def epub_bytes(href="chapter.xhtml"):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr(
            "META-INF/container.xml",
            '<container><rootfiles><rootfile full-path="OEBPS/book.opf"/></rootfiles></container>',
        )
        z.writestr(
            "OEBPS/book.opf",
            f'<package><manifest><item id="c" href="{href}" media-type="application/xhtml+xml"/>'
            '</manifest><spine><itemref idref="c"/></spine></package>',
        )
        z.writestr(
            "OEBPS/chapter.xhtml",
            "<html><head><title>Hidden</title></head><body><h1>First chapter</h1>"
            "<p>Hello world.</p><script>evil()</script></body></html>",
        )
    return output.getvalue()


def test_epub_parser_and_rejection():
    chapters = parse_epub(epub_bytes())
    assert len(chapters) == 1
    assert "Hello world." in chapters[0][1]
    assert "evil()" not in chapters[0][1] and "Hidden" not in chapters[0][1]
    with pytest.raises(EpubError):
        parse_epub(epub_bytes("../../outside"))
    with pytest.raises(EpubError):
        parse_epub(b"not an epub")


class TestEpubApi(test_reader_m2.ReaderMilestone2Tests):
    @classmethod
    def tearDownClass(cls):
        from app.core.rate_limit import _auth_limiter

        _auth_limiter._hits.clear()
        super().tearDownClass()

    def test_import_rights_and_reader(self):
        lib = self._register_and_login("epublib@example.org", "Librarian", role="librarian")
        reader = self._register_and_login("epubreader@example.org", "Reader")
        rights = self.client.post(
            "/api/v1/content-rights",
            headers=lib,
            json={
                "source_name": "Publisher",
                "licence_name": "Permission",
                "jurisdiction": "IN",
                "allow_storage": True,
                "allow_local_processing": True,
                "allow_display": True,
                "evidence_notes": "Written grant reference 123",
            },
        ).json()
        book = self.client.post(
            "/api/v1/books",
            headers=lib,
            json={
                "title": "EPUB test",
                "language": "en",
                "publication_status": "published",
                "authors": [],
            },
        ).json()
        ed = self.client.post(
            f"/api/v1/books/{book['id']}/editions",
            headers=lib,
            json={"rights_id": rights["id"], "format_type": "epub"},
        ).json()
        url = f"/api/v1/editions/{ed['id']}/epub"
        assert self.client.post(url, headers=reader, content=epub_bytes()).status_code == 403
        assert self.client.post(url, headers=lib, content=epub_bytes()).status_code == 403
        assert (
            self.client.patch(
                f"/api/v1/content-rights/{rights['id']}",
                headers=lib,
                json={"verification_status": "verified"},
            ).status_code
            == 200
        )
        assert self.client.post(url, headers=lib, content=b"broken").status_code == 400
        response = self.client.post(url, headers=lib, content=epub_bytes())
        assert response.status_code == 201
        assert response.json()["chapter_count"] == 1
        assert self.client.post(url, headers=lib, content=epub_bytes()).status_code == 409
        result = self.client.get(f"/api/v1/editions/{ed['id']}/reader", headers=reader)
        assert result.status_code == 200
        assert "Hello world" in result.json()["chapters"][0]["content_text"]
