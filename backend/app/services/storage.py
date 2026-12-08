"""Private filesystem object storage abstraction for ingested book files."""

from __future__ import annotations

from pathlib import Path

from app.core.config import get_settings


class PrivateStorageError(ValueError):
    """Raised when a storage operation violates path safety or fails."""


class PrivateObjectStorage:
    """Stores raw PDF/EPUB binaries outside public web roots with traversal protection."""

    def __init__(self, root_dir: str | Path | None = None) -> None:
        base = root_dir if root_dir is not None else get_settings().storage_root
        self.root = Path(base).resolve()

    def _resolve_key(self, storage_key: str) -> Path:
        clean_key = storage_key.lstrip("/\\")
        candidate = (self.root / clean_key).resolve()
        if candidate != self.root and self.root not in candidate.parents:
            raise PrivateStorageError("Invalid storage key escapes private storage root.")
        return candidate

    def save_bytes(self, edition_id: str, sha256_checksum: str, ext: str, data: bytes) -> str:
        safe_ext = ext.lower().lstrip(".")
        key = f"editions/{edition_id}/{sha256_checksum}.{safe_ext}"
        target = self._resolve_key(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return key

    def read_bytes(self, storage_key: str) -> bytes:
        target = self._resolve_key(storage_key)
        if not target.is_file():
            raise FileNotFoundError(f"Stored object not found: {storage_key}")
        return target.read_bytes()

    def delete_object(self, storage_key: str) -> bool:
        target = self._resolve_key(storage_key)
        if target.is_file():
            target.unlink()
            return True
        return False
