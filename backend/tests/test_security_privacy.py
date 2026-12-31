"""Regression tests for security and privacy fixes (rights disclosure, auth, privacy)."""

from __future__ import annotations

import importlib.util
import os
import tempfile
import unittest
from datetime import UTC, datetime

HAS_FASTAPI_STACK = all(
    importlib.util.find_spec(pkg) is not None
    for pkg in ("fastapi", "sqlalchemy", "httpx", "pydantic")
)


class RateLimiterUnitTests(unittest.TestCase):
    def test_window_blocks_after_limit(self) -> None:
        from app.core.rate_limit import RateLimiter

        limiter = RateLimiter(max_requests=2, window_seconds=600)
        self.assertTrue(limiter.allow("ip-1"))
        self.assertTrue(limiter.allow("ip-1"))
        self.assertFalse(limiter.allow("ip-1"))
        self.assertTrue(limiter.allow("ip-2"))


class JwtHardeningTests(unittest.TestCase):
    def test_rejects_wrong_key_and_none_alg(self) -> None:
        import base64
        import json

        from app.security.tokens import TokenError, create_access_token, decode_access_token

        token, _, _ = create_access_token(
            subject="user-1",
            role="reader",
            secret_key="s3cret-key-at-least-32-characters-long!",
            expires_minutes=5,
        )
        with self.assertRaises(TokenError):
            decode_access_token(token, "different-key-at-least-32-characters-long!!")

        # Algorithm-confusion attempt: alg=none token must be rejected outright.
        header_obj = {"alg": "none", "typ": "JWT"}
        payload_obj = {"sub": "user-1", "jti": "fake", "type": "access", "exp": 9999999999}
        header = base64.urlsafe_b64encode(
            json.dumps(header_obj).encode()
        ).rstrip(b"=")
        payload = base64.urlsafe_b64encode(
            json.dumps(payload_obj).encode()
        ).rstrip(b"=")
        forged = f"{header.decode()}.{payload.decode()}."
        with self.assertRaises(TokenError):
            decode_access_token(forged, "s3cret-key-at-least-32-characters-long!")


@unittest.skipUnless(HAS_FASTAPI_STACK, "FastAPI/SQLAlchemy/httpx not installed")
class SecurityPrivacyApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory()
        os.environ["DATABASE_URL"] = f"sqlite:///{cls._tmpdir.name}/test_sec.db"
        os.environ["SECRET_KEY"] = "security-test-secret-at-least-32-chars-long"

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

    def setUp(self) -> None:
        from app.core.rate_limit import _auth_limiter

        _auth_limiter._hits.clear()  # these tests sign up more people than one minute allows

    def _register_login(
        self, email: str, name: str, role: str = "reader"
    ) -> tuple[str, dict[str, str]]:
        reg = self.client.post(
            "/api/v1/auth/register",
            json={"email": email, "display_name": name, "password": "StrongPassword123!"},
        )
        self.assertEqual(reg.status_code, 201, reg.text)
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
        self.assertEqual(login.status_code, 200, login.text)
        return user_id, {"Authorization": f"Bearer {login.json()['access_token']}"}

    _lib_counter = 0

    def _librarian_with_verified_book(self) -> tuple[dict[str, str], str, str]:
        SecurityPrivacyApiTests._lib_counter += 1
        _, headers = self._register_login(
            f"sec_lib_{SecurityPrivacyApiTests._lib_counter}@example.org",
            "Sec Librarian",
            role="librarian",
        )
        rights = self.client.post(
            "/api/v1/content-rights",
            headers=headers,
            json={
                "source_name": "Press Y",
                "licence_name": "CC BY",
                "jurisdiction": "IN",
                "allow_metadata": True,
                "allow_storage": True,
                "allow_display": True,
                "evidence_notes": "Grant ref RS-1; licence archived; confirmed with owner.",
                "source_url": "https://internal.licensing.example.org/deal/9",
                "copyright_owner": "Example Publisher Pvt Ltd",
            },
        )
        self.assertEqual(rights.status_code, 201, rights.text)
        rights_id = rights.json()["id"]
        verify = self.client.patch(
            f"/api/v1/content-rights/{rights_id}",
            headers=headers,
            json={"verification_status": "verified"},
        )
        self.assertEqual(verify.status_code, 200, verify.text)

        book = self.client.post(
            "/api/v1/books",
            headers=headers,
            json={
                "title": "Privacy Basics",
                "publication_status": "published",
                "authors": [{"name": "A"}],
            },
        )
        self.assertEqual(book.status_code, 201, book.text)
        book_id = book.json()["id"]
        edition = self.client.post(
            f"/api/v1/books/{book_id}/editions",
            headers=headers,
            json={"rights_id": rights_id},
        )
        self.assertEqual(edition.status_code, 201, edition.text)
        return headers, book_id, edition.json()["id"]

    def test_anonymous_catalogue_hides_internal_rights_fields(self) -> None:
        self._librarian_with_verified_book()
        anon = self.client.get("/api/v1/books")
        self.assertEqual(anon.status_code, 200)
        rights = anon.json()["items"][0]["editions"][0]["rights"]
        self.assertIsNotNone(rights)
        self.assertIn("licence_name", rights)
        internal_fields = (
            "evidence_notes", "source_url", "copyright_owner", "verified_at", "allow_display"
        )
        for internal in internal_fields:
            self.assertNotIn(internal, rights, f"anonymous catalogue leaked {internal}")

        single = self.client.get(f"/api/v1/books/{anon.json()['items'][0]['id']}")
        self.assertEqual(single.status_code, 200)
        single_rights = single.json()["editions"][0]["rights"]
        for internal in ("evidence_notes", "source_url", "copyright_owner"):
            self.assertNotIn(internal, single_rights)

    def test_invalid_token_on_public_catalogue_degrades_to_anonymous(self) -> None:
        res = self.client.get("/api/v1/books", headers={"Authorization": "Bearer not-a-real-token"})
        self.assertEqual(res.status_code, 200)

    def test_verified_transition_requires_evidence(self) -> None:
        _, headers = self._register_login(
            "sec_lib2@example.org", "Sec Librarian 2", role="librarian"
        )
        rights = self.client.post(
            "/api/v1/content-rights",
            headers=headers,
            json={"source_name": "Press Z", "licence_name": "CC BY", "jurisdiction": "US"},
        )
        rights_id = rights.json()["id"]
        # No evidence anywhere: must be rejected.
        blocked = self.client.patch(
            f"/api/v1/content-rights/{rights_id}",
            headers=headers,
            json={"verification_status": "verified"},
        )
        self.assertEqual(blocked.status_code, 400)
        # Same request carrying evidence must succeed.
        ok = self.client.patch(
            f"/api/v1/content-rights/{rights_id}",
            headers=headers,
            json={
                "verification_status": "verified",
                "evidence_notes": "Licence v4.0 confirmed via publisher email on file, 2026-11-01.",
            },
        )
        self.assertEqual(ok.status_code, 200)

    def test_deleting_account_removes_personal_data(self) -> None:
        from sqlalchemy.orm import Session

        from app.models.entities import Bookmark, ReadingProgress

        _, book_id, edition_id = self._librarian_with_verified_book()
        user_id, reader_headers = self._register_login("sec_reader@example.org", "Sec Reader")
        bm = self.client.post(
            "/api/v1/bookmarks",
            headers=reader_headers,
            json={"edition_id": edition_id, "location": "chapter:1"},
        )
        self.assertEqual(bm.status_code, 201, bm.text)
        prog = self.client.put(
            f"/api/v1/reading-progress/{edition_id}",
            headers=reader_headers,
            json={"location": "chapter:1", "progress": 25.0},
        )
        self.assertEqual(prog.status_code, 200, prog.text)

        deleted = self.client.delete("/api/v1/users/me", headers=reader_headers)
        self.assertEqual(deleted.status_code, 204)

        with Session(self.engine) as db:
            self.assertEqual(db.query(Bookmark).filter_by(user_id=user_id).count(), 0)
            self.assertEqual(db.query(ReadingProgress).filter_by(user_id=user_id).count(), 0)

    def test_last_admin_cannot_delete_their_account(self) -> None:
        from sqlalchemy.orm import Session

        from app.models.entities import User

        with Session(self.engine) as db:
            db.query(User).filter_by(role="admin").update({"role": "reader"})
            db.commit()
        _, only = self._register_login("sec_only@example.org", "Only Admin", role="admin")
        blocked = self.client.delete("/api/v1/users/me", headers=only)
        self.assertEqual(blocked.status_code, 409, blocked.text)
        self.assertEqual(self.client.get("/api/v1/users/me", headers=only).status_code, 200)

        self._register_login("sec_second@example.org", "Second Admin", role="admin")
        self.assertEqual(self.client.delete("/api/v1/users/me", headers=only).status_code, 204)

    def test_catalogue_pages_neither_repeat_nor_skip_books_added_together(self) -> None:
        from sqlalchemy.orm import Session

        from app.models.entities import Book

        _, lib = self._register_login("sec_pages@example.org", "Pages", role="librarian")
        with Session(self.engine) as db:
            moment = datetime(2020, 1, 1, tzinfo=UTC)
            for n in range(9):
                db.add(Book(title=f"Paged {n}", publication_status="published", created_at=moment))
            db.commit()
        seen = []
        for offset in range(0, 9, 2):
            page = self.client.get(
                "/api/v1/books", params={"q": "Paged", "limit": 2, "offset": offset}, headers=lib
            ).json()
            self.assertEqual(page["total"], 9)
            seen += [book["id"] for book in page["items"]]
        self.assertEqual(len(seen), 9)
        self.assertEqual(seen, sorted(seen))

    def test_cannot_demote_last_admin(self) -> None:
        admin1_id, admin1 = self._register_login(
            "sec_admin1@example.org", "Sec Admin 1", role="admin"
        )
        blocked = self.client.patch(
            f"/api/v1/admin/users/{admin1_id}/role",
            headers=admin1,
            json={"role": "librarian"},
        )
        self.assertEqual(blocked.status_code, 409)

        admin2_id, admin2 = self._register_login(
            "sec_admin2@example.org", "Sec Admin 2", role="admin"
        )
        allowed = self.client.patch(
            f"/api/v1/admin/users/{admin2_id}/role",
            headers=admin1,
            json={"role": "librarian"},
        )
        self.assertEqual(allowed.status_code, 200, allowed.text)


if __name__ == "__main__":
    unittest.main()
