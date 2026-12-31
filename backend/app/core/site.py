"""Serves the built frontend beside the API, for deployments with one container (WEB_ROOT)."""

from __future__ import annotations

from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    ),
    "Referrer-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff",
}


class Site(StaticFiles):
    """Static files, with the app's own page for every address that the app handles itself."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            response = await super().get_response(path, scope)
        except HTTPException as exc:
            if exc.status_code != 404 or path.split("/")[0] in {"api", "assets"}:
                raise
            path = "index.html"
            response = await super().get_response(path, scope)
        response.headers.update(HEADERS)
        # Built files are named by their content. The page that names them is not.
        is_built = path.startswith("assets/")
        response.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable" if is_built else "no-cache"
        )
        return response
