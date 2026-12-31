"""Milestone 2 API integration tests for Reader, progress, annotations, privacy, and search."""

from __future__ import annotations

import importlib.util
import os
import tempfile
import unittest
from datetime import UTC, datetime, timedelta

HAS_FASTAPI_STACK = all(
    importlib.util.find_spec(pkg) is not None
    for pkg in ("fastapi", "sqlalchemy", "httpx", "pydantic")
)


@unittest.skipUnless(HAS_FASTAPI_STACK, "FastAPI/SQLAlchemy/httpx not installed")
class ReaderMilestone2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory()
        os.environ["DATABASE_URL"] = f"sqlite:///{cls._tmpdir.name}/test_m2.db"
        os.environ["SECRET_KEY"] = "m2-integration-test-secret-at-least-32-chars"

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
        from app.database.session import dispose_engine

        cls.client.close()
        cls.engine.dispose()
        dispose_engine()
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

    def test_reader_annotations_search_expiry_and_privacy_isolation(self) -> None:
        librarian_headers = self._register_and_login(
            "lib_m2@example.org", "Librarian M2", role="librarian"
        )
        reader_a_headers = self._register_and_login("reader_a@example.org", "Reader A")
        reader_b_headers = self._register_and_login("reader_b@example.org", "Reader B")

        # Create verified rights with storage + display
        rights_res = self.client.post(
            "/api/v1/content-rights",
            headers=librarian_headers,
            json={
                "source_name": "ReadSphere Press",
                "licence_name": "CC BY",
                "licence_version": "4.0",
                "jurisdiction": "GLOBAL-CC",
                "allow_metadata": True,
                "allow_storage": True,
                "allow_local_processing": True,
                "allow_display": True,
                "attribution_text": "Licensed under CC BY 4.0",
                "evidence_notes": (
                    "Publisher licence grant ref RS-2026-014; CC BY 4.0; "
                    "archived copy in licensing drive."
                ),
            },
        )
        self.assertEqual(rights_res.status_code, 201)
        rights_id = rights_res.json()["id"]

        verify_res = self.client.patch(
            f"/api/v1/content-rights/{rights_id}",
            headers=librarian_headers,
            json={"verification_status": "verified"},
        )
        self.assertEqual(verify_res.status_code, 200)

        # Create book and active edition
        book_res = self.client.post(
            "/api/v1/books",
            headers=librarian_headers,
            json={
                "title": "Foundations of Knowledge Graphs",
                "language": "en",
                "subjects": ["Computer Science"],
                "publication_status": "published",
                "authors": [{"name": "ReadSphere Editorial"}],
            },
        )
        self.assertEqual(book_res.status_code, 201)
        book_id = book_res.json()["id"]

        ed_res = self.client.post(
            f"/api/v1/books/{book_id}/editions",
            headers=librarian_headers,
            json={"rights_id": rights_id, "edition_label": "Digital v1", "format_type": "epub"},
        )
        self.assertEqual(ed_res.status_code, 201)
        edition_id = ed_res.json()["id"]

        # Reader cannot add chapters (RBAC)
        forbidden_ch = self.client.post(
            f"/api/v1/editions/{edition_id}/chapters",
            headers=reader_a_headers,
            json={"chapter_number": 1, "title": "Ch1", "content_text": "Denied"},
        )
        self.assertEqual(forbidden_ch.status_code, 403)

        # Librarian adds 2 chapters
        ch1 = self.client.post(
            f"/api/v1/editions/{edition_id}/chapters",
            headers=librarian_headers,
            json={
                "chapter_number": 1,
                "title": "Graphs and Provenance",
                "content_text": "Knowledge graphs connect concepts with explicit provenance.",
            },
        )
        self.assertEqual(ch1.status_code, 201)

        ch2 = self.client.post(
            f"/api/v1/editions/{edition_id}/chapters",
            headers=librarian_headers,
            json={
                "chapter_number": 2,
                "title": "Learner State Modelling",
                "content_text": "Mastery evidence requires assessment rather than reading time.",
            },
        )
        self.assertEqual(ch2.status_code, 201)

        # Reader A opens reader and searches within the book
        reader_view = self.client.get(
            f"/api/v1/editions/{edition_id}/reader", headers=reader_a_headers
        )
        self.assertEqual(reader_view.status_code, 200)
        self.assertEqual(len(reader_view.json()["chapters"]), 2)
        self.assertEqual(reader_view.json()["attribution_text"], "Licensed under CC BY 4.0")

        search_res = self.client.get(
            f"/api/v1/editions/{edition_id}/search",
            params={"q": "provenance"},
            headers=reader_a_headers,
        )
        self.assertEqual(search_res.status_code, 200)
        self.assertEqual(search_res.json()["total_hits"], 1)
        self.assertEqual(search_res.json()["hits"][0]["chapter_number"], 1)

        # Reader A saves progress, bookmark, highlight, and private note
        prog = self.client.put(
            f"/api/v1/reading-progress/{edition_id}",
            headers=reader_a_headers,
            json={"location": "chapter:2", "progress": 62.5},
        )
        self.assertEqual(prog.status_code, 200)
        self.assertEqual(prog.json()["progress"], 62.5)

        bm = self.client.post(
            "/api/v1/bookmarks",
            headers=reader_a_headers,
            json={"edition_id": edition_id, "location": "chapter:1", "label": "Key definition"},
        )
        self.assertEqual(bm.status_code, 201)
        bm_id = bm.json()["id"]

        hl = self.client.post(
            "/api/v1/highlights",
            headers=reader_a_headers,
            json={
                "edition_id": edition_id,
                "location": "chapter:2",
                "selected_text": "Mastery evidence requires assessment",
                "color": "emerald",
            },
        )
        self.assertEqual(hl.status_code, 201)
        hl_id = hl.json()["id"]

        note = self.client.post(
            "/api/v1/notes",
            headers=reader_a_headers,
            json={
                "edition_id": edition_id,
                "location": "chapter:2",
                "content": "Review assessment calibration formula.",
            },
        )
        self.assertEqual(note.status_code, 201)
        self.assertEqual(note.json()["visibility"], "private")
        note_id = note.json()["id"]

        # Privacy check: Reader B must NOT see or delete Reader A's annotations
        reader_b_view = self.client.get(
            f"/api/v1/editions/{edition_id}/reader", headers=reader_b_headers
        )
        self.assertEqual(reader_b_view.status_code, 200)
        self.assertIsNone(reader_b_view.json()["reading_progress"])
        self.assertEqual(reader_b_view.json()["bookmarks"], [])
        self.assertEqual(reader_b_view.json()["highlights"], [])
        self.assertEqual(reader_b_view.json()["notes"], [])

        self.assertEqual(
            self.client.delete(f"/api/v1/bookmarks/{bm_id}", headers=reader_b_headers).status_code,
            404,
        )
        self.assertEqual(
            self.client.delete(f"/api/v1/highlights/{hl_id}", headers=reader_b_headers).status_code,
            404,
        )
        self.assertEqual(
            self.client.patch(
                f"/api/v1/notes/{note_id}",
                headers=reader_b_headers,
                json={"content": "Tamper"},
            ).status_code,
            404,
        )

        # My Annotations gathers everything with its book's name, for its owner alone
        mine = self.client.get("/api/v1/annotations", headers=reader_a_headers).json()
        self.assertEqual([b["title"] for b in mine["books"]], ["Foundations of Knowledge Graphs"])
        self.assertEqual(mine["books"][0]["authors"], ["ReadSphere Editorial"])
        self.assertEqual(mine["books"][0]["edition_id"], edition_id)
        self.assertIsNone(mine["books"][0]["unavailable_reason"])
        self.assertEqual([x["id"] for x in mine["bookmarks"]], [bm_id])
        self.assertEqual([x["id"] for x in mine["highlights"]], [hl_id])
        self.assertEqual([x["id"] for x in mine["notes"]], [note_id])
        self.assertEqual(
            self.client.get("/api/v1/annotations", headers=reader_b_headers).json(),
            {"books": [], "bookmarks": [], "highlights": [], "notes": []},
        )
        self.assertEqual(self.client.get("/api/v1/annotations").status_code, 401)

        # Notes can be reworded but not blanked
        edited = self.client.patch(
            f"/api/v1/notes/{note_id}", headers=reader_a_headers, json={"content": "  Reworded.\n"}
        )
        self.assertEqual(edited.json()["content"], "Reworded.")
        for blank in ("", "  \n "):
            refused = self.client.patch(
                f"/api/v1/notes/{note_id}", headers=reader_a_headers, json={"content": blank}
            )
            self.assertEqual(refused.status_code, 422, refused.text)

        # A withdrawn book keeps its name, says why it is closed, and leaves the notes editable
        def set_status(value: str) -> None:
            changed = self.client.patch(
                f"/api/v1/books/{book_id}",
                headers=librarian_headers,
                json={"publication_status": value},
            )
            self.assertEqual(changed.status_code, 200, changed.text)

        set_status("unpublished")
        closed = self.client.get("/api/v1/annotations", headers=reader_a_headers).json()
        self.assertEqual(closed["books"][0]["title"], "Foundations of Knowledge Graphs")
        self.assertIn("unavailable", closed["books"][0]["unavailable_reason"])
        self.assertEqual(
            self.client.patch(
                f"/api/v1/notes/{note_id}", headers=reader_a_headers, json={"content": "Still mine"}
            ).status_code,
            200,
        )
        set_status("published")

        # Reader A can export all M2 personal reading state
        export_res = self.client.get("/api/v1/users/me/export", headers=reader_a_headers)
        self.assertEqual(export_res.status_code, 200)
        self.assertEqual(len(export_res.json()["reading_progress"]), 1)
        self.assertEqual(len(export_res.json()["bookmarks"]), 1)
        self.assertEqual(len(export_res.json()["highlights"]), 1)
        self.assertEqual(len(export_res.json()["reading_notes"]), 1)

        # Expired edition returns clear unavailable state (FR-018)
        expired_ed = self.client.post(
            f"/api/v1/books/{book_id}/editions",
            headers=librarian_headers,
            json={
                "rights_id": rights_id,
                "edition_label": "Expired Loan Edition",
                "format_type": "pdf",
                "access_expires_at": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
            },
        )
        self.assertEqual(expired_ed.status_code, 201)
        expired_id = expired_ed.json()["id"]

        expired_open = self.client.get(
            f"/api/v1/editions/{expired_id}/reader", headers=reader_a_headers
        )
        self.assertEqual(expired_open.status_code, 403)
        self.assertIn("ended", expired_open.json()["detail"])
