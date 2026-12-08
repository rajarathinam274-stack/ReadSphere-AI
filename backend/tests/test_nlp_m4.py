"""Milestone 4 unit & integration tests for taxonomy, TF-IDF baselines, concepts, and evals."""

from __future__ import annotations

import importlib.util
import os
import tempfile
import unittest

HAS_NLP_STACK = all(
    importlib.util.find_spec(pkg) is not None
    for pkg in ("fastapi", "sqlalchemy", "httpx", "pydantic", "sklearn")
)


@unittest.skipUnless(HAS_NLP_STACK, "FastAPI/SQLAlchemy/scikit-learn not installed")
class NlpMilestone4Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory()
        os.environ["DATABASE_URL"] = f"sqlite:///{cls._tmpdir.name}/test_m4.db"
        os.environ["SECRET_KEY"] = "m4-integration-test-secret-at-least-32-chars"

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

    def test_evaluation_baselines_have_no_work_leakage(self) -> None:
        from app.services.concept_extraction import evaluate_concept_extraction
        from app.services.nlp_classification import evaluate_classifiers

        clf_runs = evaluate_classifiers(seed=42)
        self.assertEqual(len(clf_runs), 2)
        for run in clf_runs:
            self.assertGreater(run.metrics["macro_f1"], 0.5)
            self.assertGreater(run.metrics["accuracy"], 0.5)
            self.assertEqual(run.config["train_works"] + run.config["test_works"], 32)

        concept_runs = evaluate_concept_extraction()
        self.assertEqual(len(concept_runs), 2)
        self.assertGreater(concept_runs[0].metrics["micro_f1"], 0.7)

    def test_rights_gated_nlp_analysis_idempotency_review_and_eval_endpoints(self) -> None:
        lib_headers = self._register_and_login("lib_m4@example.org", "Lib M4", role="librarian")
        reader_headers = self._register_and_login("reader_m4@example.org", "Reader M4")

        # Taxonomy endpoint returns 8 curated categories
        tax_res = self.client.get("/api/v1/nlp/taxonomy")
        self.assertEqual(tax_res.status_code, 200)
        self.assertGreaterEqual(len(tax_res.json()), 8)

        # Create book
        book = self.client.post(
            "/api/v1/books",
            headers=lib_headers,
            json={
                "title": "Distributed Retrieval Systems",
                "description": "Foundations of Raft consensus and hybrid semantic retrieval.",
                "language": "en",
                "subjects": ["Systems"],
                "publication_status": "published",
                "authors": [{"name": "Grace Hopper"}],
            },
        ).json()

        # Edition without allow_local_processing is blocked from NLP analysis (403)
        no_proc_rights = self.client.post(
            "/api/v1/content-rights",
            headers=lib_headers,
            json={
                "source_name": "Restricted NLP Archive",
                "licence_name": "Display Only",
                "jurisdiction": "US",
                "allow_metadata": True,
                "allow_storage": True,
                "allow_local_processing": False,
                "allow_display": True,
                "evidence_notes": "Display allowed; automated NLP disallowed.",
            },
        ).json()
        self.client.patch(
            f"/api/v1/content-rights/{no_proc_rights['id']}",
            headers=lib_headers,
            json={"verification_status": "verified"},
        )
        blocked_ed = self.client.post(
            f"/api/v1/books/{book['id']}/editions",
            headers=lib_headers,
            json={"rights_id": no_proc_rights["id"], "format_type": "digital"},
        ).json()
        blocked_analyze = self.client.post(
            f"/api/v1/editions/{blocked_ed['id']}/analyze",
            headers=lib_headers,
            json={"classifier_type": "logistic_regression"},
        )
        self.assertEqual(blocked_analyze.status_code, 403)

        # Verified edition with allow_local_processing & allow_display
        ok_rights = self.client.post(
            "/api/v1/content-rights",
            headers=lib_headers,
            json={
                "source_name": "Open Textbooks Initiative",
                "licence_name": "CC BY",
                "jurisdiction": "GLOBAL-CC",
                "allow_metadata": True,
                "allow_storage": True,
                "allow_local_processing": True,
                "allow_display": True,
                "evidence_notes": "Verified CC BY 4.0 full processing rights.",
            },
        ).json()
        self.client.patch(
            f"/api/v1/content-rights/{ok_rights['id']}",
            headers=lib_headers,
            json={"verification_status": "verified"},
        )
        ed = self.client.post(
            f"/api/v1/books/{book['id']}/editions",
            headers=lib_headers,
            json={"rights_id": ok_rights["id"], "format_type": "digital"},
        ).json()

        self.client.post(
            f"/api/v1/editions/{ed['id']}/chapters",
            headers=lib_headers,
            json={
                "chapter_number": 1,
                "title": "Consensus & Indexing",
                "content_text": (
                    "Distributed consensus protocols such as Raft combine write-ahead logs with "
                    "quorum replication. Modern information retrieval also uses BM25 ranking and "
                    "vector embeddings for Retrieval-Augmented Generation."
                ),
            },
        )

        # Reader cannot trigger write analysis (403)
        reader_post = self.client.post(
            f"/api/v1/editions/{ed['id']}/analyze",
            headers=reader_headers,
            json={"classifier_type": "logistic_regression"},
        )
        self.assertEqual(reader_post.status_code, 403)

        # Librarian analyzes edition -> predicts categories + extracts concepts with provenance
        res = self.client.post(
            f"/api/v1/editions/{ed['id']}/analyze",
            headers=lib_headers,
            json={"classifier_type": "logistic_regression", "include_noun_phrases": True},
        )
        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertGreaterEqual(len(body["categories"]), 1)
        slugs = {c["concept_id"]: c for c in body["concepts"]}
        self.assertGreaterEqual(len(slugs), 3)

        first_link = body["concepts"][0]
        self.assertEqual(first_link["validation_status"], "ai_suggested")
        self.assertTrue(first_link["source_span"])

        # Human review transitions validation_status to human_reviewed
        review_res = self.client.patch(
            f"/api/v1/edition-concepts/{first_link['id']}",
            headers=lib_headers,
            json={"validation_status": "human_reviewed"},
        )
        self.assertEqual(review_res.status_code, 200)
        self.assertEqual(review_res.json()["validation_status"], "human_reviewed")

        # Re-running analysis preserves human_reviewed decision without duplicates
        rerun = self.client.post(
            f"/api/v1/editions/{ed['id']}/analyze",
            headers=lib_headers,
            json={"classifier_type": "linear_svm", "include_noun_phrases": True},
        )
        self.assertEqual(rerun.status_code, 200)
        reviewed_after = [
            c for c in rerun.json()["concepts"] if c["id"] == first_link["id"]
        ]
        self.assertEqual(len(reviewed_after), 1)
        self.assertEqual(reviewed_after[0]["validation_status"], "human_reviewed")

        # Reader can view analysis results
        get_analysis = self.client.get(
            f"/api/v1/editions/{ed['id']}/analysis", headers=reader_headers
        )
        self.assertEqual(get_analysis.status_code, 200)
        self.assertGreaterEqual(len(get_analysis.json()["concepts"]), 3)

        # Run & fetch evaluation benchmarks
        eval_post = self.client.post(
            "/api/v1/nlp/evaluate", headers=lib_headers, json={"seed": 42}
        )
        self.assertEqual(eval_post.status_code, 200)
        self.assertEqual(len(eval_post.json()), 4)
        eval_list = self.client.get("/api/v1/nlp/evaluations", headers=reader_headers)
        self.assertEqual(eval_list.status_code, 200)
        self.assertEqual(len(eval_list.json()), 4)
