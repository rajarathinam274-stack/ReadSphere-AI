"""The one-container deployment serves the frontend beside the API."""

from __future__ import annotations

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app import main
from app.core.config import get_settings


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-at-least-32-characters-long")
    (tmp_path / "secret.txt").write_text("outside")
    site = tmp_path / "site"
    (site / "assets").mkdir(parents=True)
    (site / "index.html").write_text("<title>App</title>")
    (site / "assets" / "app-1a2b.js").write_text("1")
    settings = replace(get_settings(), web_root=str(site))
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    return TestClient(main.create_app())


def test_every_page_address_opens_the_app(client):
    for path in ("/", "/library", "/books/abc", "/read/abc/chapter/2", "/?q=dune"):
        page = client.get(path)
        assert (page.status_code, page.text) == (200, "<title>App</title>"), path
        assert page.headers["cache-control"] == "no-cache"
        assert "frame-ancestors 'none'" in page.headers["content-security-policy"]


def test_built_files_are_kept_by_browsers_and_missing_ones_are_missing(client):
    assert "immutable" in client.get("/assets/app-1a2b.js").headers["cache-control"]
    assert client.get("/assets/gone.js").status_code == 404


def test_the_api_keeps_its_own_answers(client):
    assert client.get("/api/v1/openapi.json").json()["openapi"]
    missing = client.get("/api/v1/nothing-here")
    assert missing.status_code == 404 and missing.headers["content-type"] == "application/json"


def test_files_outside_the_site_stay_private(client):
    for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/assets/..%2f..%2fsecret.txt"):
        assert "outside" not in client.get(path).text


def test_no_site_unless_asked_for(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-at-least-32-characters-long")
    assert TestClient(main.create_app()).get("/").status_code == 404
