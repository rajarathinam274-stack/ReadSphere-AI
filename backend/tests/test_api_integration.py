"""End-to-end API integration tests for Milestone 1 (requires FastAPI, SQLAlchemy, httpx)."""

from __future__ import annotations

import importlib.util
import os
import tempfile
import unittest

HAS_FASTAPI_STACK = all(
    importlib.util.find_spec(pkg) is not None
    for pkg in ("fastapi", "sqlalchemy", "httpx", "pydantic")
)


@unittest.skipUnless(
    HAS_FASTAPI_STACK, "FastAPI/SQLAlchemy/httpx not installed in current Python environment"
)
class ApiIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory()
        os.environ["DATABASE_URL"] = f"sqlite:///{cls._tmpdir.name}/test_api.db"
        os.environ["SECRET_KEY"] = "integration-test-secret-key-at-least-32-chars"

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

    def test_auth_rbac_books_and_rights_flow(self) -> None:
        # 1. Health check
        health = self.client.get("/api/v1/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "ok")

        # 2. Register reader
        reg = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": "reader@example.org",
                "display_name": "Ada Reader",
                "password": "StrongPassword123!",
            },
        )
        self.assertEqual(reg.status_code, 201)
        reader_id = reg.json()["id"]
        self.assertEqual(reg.json()["role"], "reader")

        # 3. Login reader
        login = self.client.post(
            "/api/v1/auth/login",
            json={"email": "reader@example.org", "password": "StrongPassword123!"},
        )
        self.assertEqual(login.status_code, 200)
        reader_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        # 4. Reader cannot create books (RBAC check)
        forbidden_create = self.client.post(
            "/api/v1/books",
            headers=reader_headers,
            json={
                "title": "Unauthorized Book",
                "language": "en",
                "publication_status": "published",
            },
        )
        self.assertEqual(forbidden_create.status_code, 403)

        # 5. Promote test user to librarian directly via DB to test librarian workflow
        from sqlalchemy.orm import Session

        from app.models.entities import User

        with Session(self.engine) as db:
            user = db.get(User, reader_id)
            assert user is not None
            user.role = "librarian"
            db.commit()

        # 6. Create content rights (pending initially)
        rights_res = self.client.post(
            "/api/v1/content-rights",
            headers=reader_headers,
            json={
                "source_name": "OpenStax",
                "licence_name": "CC BY",
                "licence_version": "4.0",
                "jurisdiction": "GLOBAL-CC",
                "allow_metadata": True,
                "allow_storage": True,
                "allow_local_processing": True,
                "allow_display": True,
                "evidence_notes": (
                    "OpenStax terms page: CC BY 4.0 requires attribution; "
                    "retained on file."
                ),
            },
        )
        self.assertEqual(rights_res.status_code, 201)
        rights_id = rights_res.json()["id"]

        # 7. Create published book + edition linked to pending rights
        book_res = self.client.post(
            "/api/v1/books",
            headers=reader_headers,
            json={
                "title": "Introduction to Linear Algebra",
                "language": "en",
                "subjects": ["Mathematics"],
                "publication_status": "published",
                "authors": [{"name": "Test Author"}],
            },
        )
        self.assertEqual(book_res.status_code, 201)
        book_id = book_res.json()["id"]

        edition_res = self.client.post(
            f"/api/v1/books/{book_id}/editions",
            headers=reader_headers,
            json={"rights_id": rights_id, "edition_label": "1st Edition", "format_type": "pdf"},
        )
        self.assertEqual(edition_res.status_code, 201)

        # 8. Content display blocked while rights status is pending
        blocked_content = self.client.get(
            f"/api/v1/books/{book_id}/content", headers=reader_headers
        )
        self.assertEqual(blocked_content.status_code, 403)

        # 9. Verify rights and re-check content endpoint
        verify_res = self.client.patch(
            f"/api/v1/content-rights/{rights_id}",
            headers=reader_headers,
            json={"verification_status": "verified"},
        )
        self.assertEqual(verify_res.status_code, 200)

        allowed_content = self.client.get(
            f"/api/v1/books/{book_id}/content", headers=reader_headers
        )
        self.assertEqual(allowed_content.status_code, 200)

        # 10. Data export & logout revoke token
        export_res = self.client.get("/api/v1/users/me/export", headers=reader_headers)
        self.assertEqual(export_res.status_code, 200)
        self.assertEqual(export_res.json()["user"]["email"], "reader@example.org")

        logout_res = self.client.post("/api/v1/auth/logout", headers=reader_headers)
        self.assertEqual(logout_res.status_code, 204)

        after_logout = self.client.get("/api/v1/users/me", headers=reader_headers)
        self.assertEqual(after_logout.status_code, 401)


if __name__ == "__main__":
    unittest.main()
