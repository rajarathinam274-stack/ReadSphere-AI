"""Milestone 3 unit & integration tests for rights-aware PDF/EPUB ingestion."""

from __future__ import annotations

import importlib.util
import io
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

HAS_INGESTION_STACK = all(
    importlib.util.find_spec(pkg) is not None
    for pkg in ("fastapi", "sqlalchemy", "httpx", "pydantic", "pypdf", "ebooklib", "bs4")
)


def _build_minimal_pdf(pages_text: list[str]) -> bytes:
    """Create a minimal valid multi-page PDF with Helvetica text streams."""
    objects: list[bytes] = []

    def add_obj(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    # 1: Catalog, 2: Pages placeholder, 3: Font
    add_obj(b"<< /Type /Catalog /Pages 2 0 R >>")
    add_obj(b"")  # filled after pages are created
    font_num = add_obj(
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    )

    page_nums: list[int] = []
    for text in pages_text:
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        lines = escaped.split("\n")
        stream_ops = ["BT", "/F1 12 Tf", "72 720 Td"]
        for idx, line in enumerate(lines):
            if idx > 0:
                stream_ops.append("0 -16 Td")
            stream_ops.append(f"({line}) Tj")
        stream_ops.append("ET")
        stream_bytes = "\n".join(stream_ops).encode("latin-1", errors="replace")
        content_num = add_obj(
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream"
        )
        page_num = add_obj(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                f"/Resources << /Font << /F1 {font_num} 0 R >> >> "
                f"/Contents {content_num} 0 R >>"
            ).encode("ascii")
        )
        page_nums.append(page_num)

    kids = " ".join(f"{n} 0 R" for n in page_nums)
    objects[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_nums)} >>".encode("ascii")

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for idx, body in enumerate(objects, start=1):
        offsets.append(buf.tell())
        buf.write(f"{idx} 0 obj\n".encode("ascii"))
        buf.write(body)
        buf.write(b"\nendobj\n")

    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    return buf.getvalue()


def _build_minimal_epub(chapters: list[tuple[str, str]]) -> bytes:
    """Create an in-memory valid EPUB archive with ebooklib."""
    from ebooklib import epub

    book = epub.EpubBook()
    book.set_identifier("readsphere-test-epub")
    book.set_title("ReadSphere EPUB Test")
    book.set_language("en")

    spine: list[object] = ["nav"]
    toc = []
    for idx, (title, body) in enumerate(chapters, start=1):
        ch = epub.EpubHtml(title=title, file_name=f"chap_{idx}.xhtml", lang="en")
        ch.content = f"<html><body><h1>{title}</h1><p>{body}</p></body></html>"
        book.add_item(ch)
        spine.append(ch)
        toc.append(ch)

    book.toc = tuple(toc)
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = spine

    with tempfile.NamedTemporaryFile(suffix=".epub", delete=False) as tmp:
        tmp_path = tmp.name
    try:
        epub.write_epub(tmp_path, book)
        return Path(tmp_path).read_bytes()
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


def _build_epub_with_contents_page(
    *, spine: str, contents_properties: str = "", guide: str = ""
) -> bytes:
    """Create an EPUB with a contents page, one chapter and notes left out of the spine."""
    page = '<html xmlns="http://www.w3.org/1999/xhtml"><body>{}</body></html>'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip")
        archive.writestr(
            "META-INF/container.xml",
            '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
            '<rootfiles><rootfile full-path="OEBPS/book.opf" '
            'media-type="application/oebps-package+xml"/></rootfiles></container>',
        )
        archive.writestr(
            "OEBPS/book.opf",
            '<package xmlns="http://www.idpf.org/2007/opf" version="3.0">'
            '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>T</dc:title></metadata>'
            "<manifest>"
            f'<item id="contents" href="contents%20page.xhtml" media-type="application/xhtml+xml"'
            f"{contents_properties}/>"
            '<item id="one" href="one.xhtml" media-type="application/xhtml+xml"/>'
            '<item id="notes" href="notes.xhtml" media-type="application/xhtml+xml"/>'
            f"</manifest><spine>{spine}</spine>{guide}</package>",
        )
        archive.writestr(
            "OEBPS/contents page.xhtml",
            page.format('<nav><h1>Contents</h1><ol><li><a href="one.xhtml">1</a></li></ol></nav>'),
        )
        archive.writestr("OEBPS/one.xhtml", page.format("<h1>One</h1><p>First chapter.</p>"))
        archive.writestr("OEBPS/notes.xhtml", page.format("<h1>Notes</h1><p>A note.</p>"))
    return buf.getvalue()


@unittest.skipUnless(HAS_INGESTION_STACK, "Ingestion dependencies not installed")
class EpubContentsPageTests(unittest.TestCase):
    NAV = ' properties="nav"'
    GUIDE = '<guide><reference type="toc" href="contents%20page.xhtml#top"/></guide>'

    def _titles(self, **package: str) -> list[str]:
        from app.services.parsers import extract_epub_chapters

        chapters, _ = extract_epub_chapters(_build_epub_with_contents_page(**package))
        return [chapter.title for chapter in chapters]

    def test_contents_page_missing_from_spine_is_not_a_chapter(self) -> None:
        titles = self._titles(spine='<itemref idref="one"/>', contents_properties=self.NAV)
        self.assertEqual(titles, ["One", "Notes"])

    def test_non_linear_contents_page_is_not_a_chapter(self) -> None:
        titles = self._titles(
            spine='<itemref idref="one"/><itemref idref="contents" linear="no"/>',
            contents_properties=self.NAV,
        )
        self.assertEqual(titles, ["One", "Notes"])

    def test_epub2_guide_contents_page_missing_from_spine_is_not_a_chapter(self) -> None:
        titles = self._titles(spine='<itemref idref="one"/>', guide=self.GUIDE)
        self.assertEqual(titles, ["One", "Notes"])

    def test_contents_page_in_linear_reading_order_is_kept(self) -> None:
        titles = self._titles(
            spine='<itemref idref="contents"/><itemref idref="one"/>',
            contents_properties=self.NAV,
        )
        self.assertEqual(titles, ["Contents", "One", "Notes"])


@unittest.skipUnless(HAS_INGESTION_STACK, "Ingestion dependencies not installed")
class IngestionMilestone3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory()
        os.environ["DATABASE_URL"] = f"sqlite:///{cls._tmpdir.name}/test_m3.db"
        os.environ["STORAGE_ROOT"] = str(Path(cls._tmpdir.name) / "private_storage")
        os.environ["SECRET_KEY"] = "m3-integration-test-secret-at-least-32-chars"

        from fastapi.testclient import TestClient

        from app.core.config import get_settings
        from app.database.session import Base, build_engine, dispose_engine
        from app.main import create_app

        dispose_engine()
        get_settings.cache_clear()
        engine = build_engine(os.environ["DATABASE_URL"])
        Base.metadata.create_all(bind=engine)
        cls.engine = engine
        cls.client = TestClient(create_app())

    @classmethod
    def tearDownClass(cls) -> None:
        from app.core.config import get_settings
        from app.database.session import dispose_engine

        cls.client.close()
        cls.engine.dispose()
        dispose_engine()
        get_settings.cache_clear()
        cls._tmpdir.cleanup()

    def _register_and_login(self, email: str, name: str, role: str = "reader") -> dict[str, str]:
        reg = self.client.post(
            "/api/v1/auth/register",
            json={"email": email, "display_name": name, "password": "StrongPassword123!"},
        )
        self.assertEqual(reg.status_code, 201)
        user_id = reg.json()["id"]
        if role != "reader":
            from sqlalchemy.orm import Session

            from app.models.entities import User

            with Session(self.engine) as db:
                u = db.get(User, user_id)
                assert u is not None
                u.role = role
                db.commit()

        login = self.client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "StrongPassword123!"},
        )
        self.assertEqual(login.status_code, 200)
        return {"Authorization": f"Bearer {login.json()['access_token']}"}

    def test_validation_chunking_and_storage_traversal_guard(self) -> None:
        from app.services.parsers import (
            FileValidationError,
            chunk_chapter_text,
            validate_upload_bytes,
        )
        from app.services.storage import PrivateObjectStorage, PrivateStorageError

        with self.assertRaises(FileValidationError):
            validate_upload_bytes(
                filename="notes.txt", declared_mime="text/plain", data=b"hello", max_bytes=1024
            )
        with self.assertRaises(FileValidationError):
            validate_upload_bytes(
                filename="spoof.pdf",
                declared_mime="application/pdf",
                data=b"NOT_A_PDF",
                max_bytes=1024,
            )
        with self.assertRaises(FileValidationError):
            validate_upload_bytes(
                filename="empty.epub",
                declared_mime="application/epub+zip",
                data=b"",
                max_bytes=1024,
            )

        store = PrivateObjectStorage(Path(self._tmpdir.name) / "guard_test")
        with self.assertRaises(PrivateStorageError):
            store.read_bytes("../../etc/passwd")

        chunks = chunk_chapter_text("word " * 400, target_chars=400, overlap_chars=80)
        self.assertGreaterEqual(len(chunks), 4)
        self.assertEqual([c.chunk_index for c in chunks], list(range(len(chunks))))

    def test_end_to_end_pdf_and_epub_ingestion_rights_dedup_and_removal(self) -> None:
        lib_headers = self._register_and_login("lib_m3@example.org", "Lib M3", role="librarian")
        reader_headers = self._register_and_login("reader_m3@example.org", "Reader M3")

        # Book with metadata-only / no local processing rights blocks upload
        blocked_rights = self.client.post(
            "/api/v1/content-rights",
            headers=lib_headers,
            json={
                "source_name": "Restricted Publisher",
                "licence_name": "All Rights Reserved",
                "jurisdiction": "US",
                "allow_metadata": True,
                "allow_storage": True,
                "allow_local_processing": False,
                "allow_display": True,
                "evidence_notes": "Publisher contract prohibits local indexing.",
            },
        ).json()
        self.client.patch(
            f"/api/v1/content-rights/{blocked_rights['id']}",
            headers=lib_headers,
            json={"verification_status": "verified"},
        )
        book_res = self.client.post(
            "/api/v1/books",
            headers=lib_headers,
            json={
                "title": "Ingested Systems Handbook",
                "language": "en",
                "subjects": ["Systems"],
                "publication_status": "published",
                "authors": [{"name": "Ada Lovelace"}],
            },
        )
        self.assertEqual(book_res.status_code, 201)
        book_id = book_res.json()["id"]

        blocked_ed = self.client.post(
            f"/api/v1/books/{book_id}/editions",
            headers=lib_headers,
            json={"rights_id": blocked_rights["id"], "format_type": "pdf"},
        ).json()

        pdf_bytes = _build_minimal_pdf(
            [
                (
                    "Chapter 1 Foundations\n"
                    "Distributed consensus ensures fault tolerance across replicas."
                ),
                (
                    "Chapter 2 Retrieval\n"
                    "Hybrid dense and lexical search improves citation accuracy."
                ),
            ]
        )
        blocked_upload = self.client.post(
            f"/api/v1/editions/{blocked_ed['id']}/upload",
            headers=lib_headers,
            files={"file": ("handbook.pdf", pdf_bytes, "application/pdf")},
        )
        self.assertEqual(blocked_upload.status_code, 403)

        # Create verified full-rights edition for PDF ingestion
        ok_rights = self.client.post(
            "/api/v1/content-rights",
            headers=lib_headers,
            json={
                "source_name": "Open Systems Archive",
                "licence_name": "CC BY",
                "jurisdiction": "GLOBAL-CC",
                "allow_metadata": True,
                "allow_storage": True,
                "allow_local_processing": True,
                "allow_display": True,
                "attribution_text": "Open Systems Archive (CC BY 4.0)",
                "evidence_notes": "Verified CC BY 4.0 licence header in archive manifest.",
            },
        ).json()
        self.client.patch(
            f"/api/v1/content-rights/{ok_rights['id']}",
            headers=lib_headers,
            json={"verification_status": "verified"},
        )
        pdf_ed = self.client.post(
            f"/api/v1/books/{book_id}/editions",
            headers=lib_headers,
            json={
                "rights_id": ok_rights["id"],
                "edition_label": "PDF v1",
                "format_type": "digital",
            },
        ).json()

        # Spoofed magic bytes rejected with 422
        bad_upload = self.client.post(
            f"/api/v1/editions/{pdf_ed['id']}/upload",
            headers=lib_headers,
            files={"file": ("bad.pdf", b"not really pdf", "application/pdf")},
        )
        self.assertEqual(bad_upload.status_code, 422)

        # Valid PDF upload succeeds
        up = self.client.post(
            f"/api/v1/editions/{pdf_ed['id']}/upload",
            headers=lib_headers,
            files={"file": ("handbook.pdf", pdf_bytes, "application/pdf")},
            data={"process_immediately": "true"},
        )
        self.assertEqual(up.status_code, 201)
        payload = up.json()
        self.assertFalse(payload["deduplicated"])
        self.assertEqual(payload["file"]["file_format"], "pdf")
        self.assertEqual(payload["job"]["status"], "succeeded")
        self.assertEqual(payload["job"]["stats"]["chapters_created"], 2)
        self.assertGreaterEqual(payload["job"]["stats"]["chunks_created"], 2)
        file_id = payload["file"]["id"]
        job_id = payload["job"]["id"]

        # Reader can open ingested chapters & search them
        reader_view = self.client.get(
            f"/api/v1/editions/{pdf_ed['id']}/reader", headers=reader_headers
        )
        self.assertEqual(reader_view.status_code, 200)
        self.assertEqual(len(reader_view.json()["chapters"]), 2)
        self.assertIn("Distributed consensus", reader_view.json()["chapters"][0]["content_text"])

        search_res = self.client.get(
            f"/api/v1/editions/{pdf_ed['id']}/search?q=consensus", headers=reader_headers
        )
        self.assertEqual(search_res.status_code, 200)
        self.assertEqual(search_res.json()["total_hits"], 1)

        chunks_res = self.client.get(
            f"/api/v1/editions/{pdf_ed['id']}/chunks", headers=reader_headers
        )
        self.assertEqual(chunks_res.status_code, 200)
        initial_chunk_count = len(chunks_res.json())
        self.assertGreaterEqual(initial_chunk_count, 2)

        # Duplicate upload is deduplicated without duplicate chapters/chunks
        dup = self.client.post(
            f"/api/v1/editions/{pdf_ed['id']}/upload",
            headers=lib_headers,
            files={"file": ("handbook.pdf", pdf_bytes, "application/pdf")},
        )
        self.assertEqual(dup.status_code, 201)
        self.assertTrue(dup.json()["deduplicated"])

        # Idempotent retry preserves exact counts while incrementing attempts
        retry = self.client.post(
            f"/api/v1/ingestion-jobs/{job_id}/retry", headers=lib_headers
        )
        self.assertEqual(retry.status_code, 200)
        self.assertEqual(retry.json()["attempts"], 2)
        self.assertEqual(retry.json()["stats"]["chunks_created"], initial_chunk_count)

        # Restricting uploaded file blocks reader display
        restrict_res = self.client.patch(
            f"/api/v1/files/{file_id}/approval",
            headers=lib_headers,
            json={"approval_status": "restricted"},
        )
        self.assertEqual(restrict_res.status_code, 200)
        blocked_reader = self.client.get(
            f"/api/v1/editions/{pdf_ed['id']}/reader", headers=reader_headers
        )
        self.assertEqual(blocked_reader.status_code, 403)

        # Removing uploaded file cleans up stored file, chapters, and chunks
        del_res = self.client.delete(f"/api/v1/files/{file_id}", headers=lib_headers)
        self.assertEqual(del_res.status_code, 204)
        self.assertEqual(
            len(
                self.client.get(
                    f"/api/v1/editions/{pdf_ed['id']}/chunks", headers=reader_headers
                ).json()
            ),
            0,
        )

        # EPUB ingestion test on a second edition
        epub_ed = self.client.post(
            f"/api/v1/books/{book_id}/editions",
            headers=lib_headers,
            json={"rights_id": ok_rights["id"], "edition_label": "EPUB v1", "format_type": "epub"},
        ).json()
        epub_bytes = _build_minimal_epub(
            [
                ("Prologue", "Knowledge graphs connect concepts with provenance."),
                ("Epilogue", "Evidence-backed learning avoids unsupported guesses."),
            ]
        )
        epub_up = self.client.post(
            f"/api/v1/editions/{epub_ed['id']}/upload",
            headers=lib_headers,
            files={"file": ("handbook.epub", epub_bytes, "application/epub+zip")},
        )
        self.assertEqual(epub_up.status_code, 201)
        self.assertEqual(epub_up.json()["file"]["file_format"], "epub")
        self.assertEqual(epub_up.json()["job"]["status"], "succeeded")
        self.assertGreaterEqual(epub_up.json()["job"]["stats"]["chapters_created"], 2)

        # Scanned/empty PDF sets selective OCR flag
        ocr_ed = self.client.post(
            f"/api/v1/books/{book_id}/editions",
            headers=lib_headers,
            json={"rights_id": ok_rights["id"], "edition_label": "Scan PDF", "format_type": "pdf"},
        ).json()
        blank_pdf = _build_minimal_pdf([""])
        ocr_up = self.client.post(
            f"/api/v1/editions/{ocr_ed['id']}/upload",
            headers=lib_headers,
            files={"file": ("scan.pdf", blank_pdf, "application/pdf")},
        )
        self.assertEqual(ocr_up.status_code, 201)
        self.assertTrue(ocr_up.json()["file"]["needs_ocr"])
