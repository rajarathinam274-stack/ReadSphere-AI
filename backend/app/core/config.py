"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Settings:
    """Application settings sourced from environment variables with safe dev defaults."""

    app_name: str
    app_env: str
    debug: bool
    api_v1_prefix: str
    secret_key: str
    access_token_expire_minutes: int
    database_url: str
    cors_origins: tuple[str, ...]
    llm_provider: str
    embedding_model_name: str
    storage_root: str
    max_upload_bytes: int
    redis_url: str
    open_library_user_agent: str
    web_root: str
    ingestion_chunk_target_chars: int
    ingestion_chunk_overlap_chars: int

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_origins(raw: str | None) -> tuple[str, ...]:
    if not raw:
        return ("http://localhost:5173", "http://localhost:3000")
    return tuple(origin.strip() for origin in raw.split(",") if origin.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached runtime settings, validating secret key strength in production."""
    app_env = os.getenv("APP_ENV", "development")
    secret_key = os.getenv("SECRET_KEY", "CHANGE_ME_LOCAL_DEV_SECRET_AT_LEAST_32_CHARS")
    if secret_key.startswith("CHANGE_ME"):
        raise ValueError(
            "SECRET_KEY is set to the published placeholder from .env.example. "
            "Generate a strong random value, e.g. "
            'python -c "import secrets; print(secrets.token_urlsafe(48))", '
            "and set it in your local .env before starting the app."
        )
    if app_env.lower() == "production" and len(secret_key) < 32:
        raise ValueError("SECRET_KEY must be set to a strong >=32 char random value in production.")

    return Settings(
        app_name=os.getenv("APP_NAME", "ReadSphere AI"),
        app_env=app_env,
        debug=_parse_bool(os.getenv("DEBUG"), default=False),
        api_v1_prefix=os.getenv("API_V1_PREFIX", "/api/v1"),
        secret_key=secret_key,
        access_token_expire_minutes=int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60")),
        database_url=os.getenv("DATABASE_URL", "sqlite:///./readsphere_dev.db"),
        cors_origins=_parse_origins(os.getenv("CORS_ORIGINS")),
        llm_provider=os.getenv("LLM_PROVIDER", "none"),
        embedding_model_name=os.getenv(
            "EMBEDDING_MODEL_NAME", "sentence-transformers/all-MiniLM-L6-v2"
        ),
        storage_root=os.getenv("STORAGE_ROOT", "./storage/private_books"),
        max_upload_bytes=int(os.getenv("MAX_UPLOAD_BYTES", str(50 * 1024 * 1024))),
        redis_url=os.getenv("REDIS_URL", "redis://localhost:6379/0"),
        open_library_user_agent=os.getenv("OPEN_LIBRARY_USER_AGENT") or "digital-library/0.1",
        web_root=os.getenv("WEB_ROOT", ""),
        ingestion_chunk_target_chars=int(os.getenv("INGESTION_CHUNK_TARGET_CHARS", "1200")),
        ingestion_chunk_overlap_chars=int(os.getenv("INGESTION_CHUNK_OVERLAP_CHARS", "150")),
    )
