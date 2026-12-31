"""FastAPI application entrypoint and middleware configuration."""

from __future__ import annotations

import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import (
    admin,
    auth,
    books,
    content_rights,
    health,
    ingestion,
    nlp,
    open_library,
    reader,
    users,
)
from app.core.config import get_settings
from app.core.site import Site


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="ReadSphere AI — Intelligent Digital Library & Research Platform API (v1)",
        openapi_url=f"{settings.api_v1_prefix}/openapi.json",
        docs_url=f"{settings.api_v1_prefix}/docs",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def attach_trace_id(request: Request, call_next):
        trace_id = request.headers.get("X-Trace-Id") or str(uuid.uuid4())
        request.state.trace_id = trace_id
        response = await call_next(request)
        response.headers["X-Trace-Id"] = trace_id
        return response

    prefix = settings.api_v1_prefix
    app.include_router(health.router, prefix=prefix)
    app.include_router(auth.router, prefix=prefix)
    app.include_router(users.router, prefix=prefix)
    app.include_router(books.router, prefix=prefix)
    app.include_router(open_library.router, prefix=prefix)
    app.include_router(reader.router, prefix=prefix)
    app.include_router(ingestion.router, prefix=prefix)
    app.include_router(nlp.router, prefix=prefix)
    app.include_router(content_rights.router, prefix=prefix)
    app.include_router(admin.router, prefix=prefix)
    if settings.web_root:
        app.mount("/", Site(directory=settings.web_root, html=True))
    return app


app = create_app()
