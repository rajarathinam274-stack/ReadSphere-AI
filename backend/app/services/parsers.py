"""File validation, PDF/EPUB parsing, OCR detection, and chapter-aware chunking (M3)."""

from __future__ import annotations

import hashlib
import io
import os
import re
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

from bs4 import BeautifulSoup
from ebooklib import ITEM_DOCUMENT, epub
from pypdf import PdfReader


class FileValidationError(ValueError):
    """Raised when an uploaded file fails extension, size, or magic-byte validation."""


@dataclass(frozen=True)
class ValidatedUpload:
    file_format: str
    mime_type: str
    sha256_checksum: str
    byte_size: int


@dataclass(frozen=True)
class ExtractedChapter:
    chapter_number: int
    title: str
    content_text: str
    location_metadata: dict


@dataclass(frozen=True)
class ChunkSlice:
    chunk_index: int
    content_text: str
    char_count: int
    token_estimate: int
    char_start: int
    char_end: int
    checksum: str


ALLOWED_MIMES = {
    "pdf": {"application/pdf", "application/x-pdf", "application/octet-stream", ""},
    "epub": {"application/epub+zip", "application/zip", "application/octet-stream", ""},
}


def validate_upload_bytes(
    *,
    filename: str,
    declared_mime: str | None,
    data: bytes,
    max_bytes: int,
) -> ValidatedUpload:
    """Validate file extension, non-empty size limit, and binary magic signature."""
    byte_size = len(data)
    if byte_size == 0:
        raise FileValidationError("Uploaded file is empty.")
    if byte_size > max_bytes:
        raise FileValidationError(
            f"Uploaded file exceeds maximum allowed size ({max_bytes} bytes)."
        )

    ext = Path(filename or "").suffix.lower().lstrip(".")
    if ext not in {"pdf", "epub"}:
        raise FileValidationError("Only .pdf and .epub files are supported in v1.0.")

    mime = (declared_mime or "").split(";")[0].strip().lower()
    if mime and mime not in ALLOWED_MIMES[ext]:
        raise FileValidationError(f"Unsupported MIME type '{mime}' for .{ext} upload.")

    if ext == "pdf":
        if not data.startswith(b"%PDF-"):
            raise FileValidationError("Invalid PDF signature: file does not start with %PDF-.")
        canonical_mime = "application/pdf"
    else:
        if not data.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
            raise FileValidationError("Invalid EPUB signature: expected ZIP container header.")
        try:
            with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
                names = set(zf.namelist())
                if "META-INF/container.xml" not in names and "mimetype" not in names:
                    raise FileValidationError(
                        "Invalid EPUB archive: missing META-INF/container.xml or mimetype."
                    )
        except zipfile.BadZipFile as exc:
            raise FileValidationError("Corrupted EPUB ZIP container.") from exc
        canonical_mime = "application/epub+zip"

    checksum = hashlib.sha256(data).hexdigest()
    return ValidatedUpload(
        file_format=ext,
        mime_type=canonical_mime,
        sha256_checksum=checksum,
        byte_size=byte_size,
    )


def _normalize_text(text: str) -> str:
    cleaned = re.sub(r"\r\n?", "\n", text)
    cleaned = re.sub(r"[ \t]+\n", "\n", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def extract_pdf_chapters(data: bytes) -> tuple[list[ExtractedChapter], bool, dict]:
    """Extract chapterized text from a PDF and flag pages needing selective OCR."""
    reader = PdfReader(io.BytesIO(data))
    total_pages = len(reader.pages)
    if total_pages == 0:
        raise FileValidationError("PDF contains zero pages.")

    page_texts: list[tuple[int, str]] = []
    ocr_pages: list[int] = []
    for idx, page in enumerate(reader.pages, start=1):
        raw = page.extract_text() or ""
        normalized = _normalize_text(raw)
        alnum_count = sum(1 for ch in normalized if ch.isalnum())
        if alnum_count < 15:
            ocr_pages.append(idx)
        page_texts.append((idx, normalized))

    needs_ocr = len(ocr_pages) > 0
    chapters: list[ExtractedChapter] = []

    # Group pages into logical chapters using "Chapter N" headings or page windows.
    current_title = "Section 1"
    current_pages: list[int] = []
    current_chunks: list[str] = []

    def _flush_chapter() -> None:
        combined = _normalize_text("\n\n".join(part for part in current_chunks if part))
        if not combined:
            return
        ch_num = len(chapters) + 1
        chapters.append(
            ExtractedChapter(
                chapter_number=ch_num,
                title=current_title,
                content_text=combined,
                location_metadata={
                    "source_format": "pdf",
                    "page_start": current_pages[0],
                    "page_end": current_pages[-1],
                    "ocr_flagged_pages": [p for p in current_pages if p in ocr_pages],
                },
            )
        )

    heading_pattern = re.compile(r"^\s*(chapter\s+\d+[^\n]{0,120})", re.IGNORECASE | re.MULTILINE)
    for page_num, text in page_texts:
        match = heading_pattern.search(text)
        if match and current_chunks:
            _flush_chapter()
            current_title = match.group(1).strip()
            current_pages = [page_num]
            current_chunks = [text]
        else:
            if match and not current_chunks:
                current_title = match.group(1).strip()
            elif not current_chunks:
                current_title = f"Pages {page_num}"
            current_pages.append(page_num)
            if text:
                current_chunks.append(text)
            if len(current_pages) >= 15:
                _flush_chapter()
                current_pages = []
                current_chunks = []
                current_title = f"Pages {page_num + 1}"

    _flush_chapter()

    if not chapters:
        chapters.append(
            ExtractedChapter(
                chapter_number=1,
                title="Document (OCR Required)",
                content_text="[No extractable text layer found; queued for selective OCR.]",
                location_metadata={
                    "source_format": "pdf",
                    "page_start": 1,
                    "page_end": total_pages,
                    "ocr_flagged_pages": ocr_pages,
                },
            )
        )

    stats = {
        "total_pages": total_pages,
        "ocr_pages_count": len(ocr_pages),
        "ocr_pages": ocr_pages,
    }
    return chapters, needs_ocr, stats


def _contents_page_ids(book: epub.EpubBook, docs_by_id: dict) -> set[str]:
    """Find contents pages declared by an EPUB 3 nav property or an EPUB 2 guide."""
    guide_paths = {
        unquote((ref["href"] or "").partition("#")[0])
        for ref in book.guide
        if ref["type"] == "toc"
    }
    return {
        item_id
        for item_id, item in docs_by_id.items()
        if isinstance(item, epub.EpubNav) or item.get_name() in guide_paths
    }


def extract_epub_chapters(data: bytes) -> tuple[list[ExtractedChapter], dict]:
    """Extract ordered spine chapters from an EPUB archive."""
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".epub", delete=False) as tmp:
            tmp.write(data)
            tmp_path = tmp.name

        book = epub.read_epub(tmp_path, options={"ignore_ncx": True})
    except Exception as exc:
        raise FileValidationError(f"Unable to parse EPUB archive: {exc}") from exc
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)

    docs_by_id = {
        item.get_id(): item
        for item in book.get_items_of_type(ITEM_DOCUMENT)
    }
    contents_ids = _contents_page_ids(book, docs_by_id)
    ordered_items = []
    seen_ids: set[str] = set()
    for spine_id, linear in getattr(book, "spine", []):
        if spine_id in contents_ids and linear == "no":
            continue
        if spine_id in docs_by_id and spine_id not in seen_ids:
            ordered_items.append(docs_by_id[spine_id])
            seen_ids.add(spine_id)
    # Keep content the spine omits, but not a contents page: it is navigation, not a chapter.
    for item_id, item in docs_by_id.items():
        if item_id not in seen_ids and item_id not in contents_ids:
            ordered_items.append(item)

    chapters: list[ExtractedChapter] = []
    for item in ordered_items:
        soup = BeautifulSoup(item.get_content(), "html.parser")
        for tag in soup(["script", "style"]):
            tag.decompose()
        heading = soup.find(["h1", "h2", "h3", "title"])
        title = heading.get_text(" ", strip=True) if heading else ""
        text = _normalize_text(soup.get_text("\n"))
        if not text:
            continue
        ch_num = len(chapters) + 1
        chapters.append(
            ExtractedChapter(
                chapter_number=ch_num,
                title=(title[:280] if title else f"Chapter {ch_num}"),
                content_text=text,
                location_metadata={
                    "source_format": "epub",
                    "spine_href": item.get_name(),
                },
            )
        )

    if not chapters:
        raise FileValidationError("EPUB contained no readable XHTML chapter content.")

    return chapters, {"spine_documents": len(ordered_items)}


def chunk_chapter_text(
    text: str,
    *,
    starting_index: int = 0,
    target_chars: int = 1200,
    overlap_chars: int = 150,
) -> list[ChunkSlice]:
    """Split chapter text deterministically into overlapping chunks for NLP & RAG."""
    clean = text.strip()
    if not clean:
        return []

    target = max(200, target_chars)
    overlap = max(0, min(overlap_chars, target // 2))
    slices: list[ChunkSlice] = []
    start = 0
    length = len(clean)

    while start < length:
        end = min(length, start + target)
        if end < length:
            para_break = clean.rfind("\n\n", start + target // 2, end)
            space_break = clean.rfind(" ", start + target // 2, end)
            if para_break != -1:
                end = para_break
            elif space_break != -1:
                end = space_break

        chunk_str = clean[start:end].strip()
        if chunk_str:
            idx = starting_index + len(slices)
            slices.append(
                ChunkSlice(
                    chunk_index=idx,
                    content_text=chunk_str,
                    char_count=len(chunk_str),
                    token_estimate=max(1, len(chunk_str.split())),
                    char_start=start,
                    char_end=end,
                    checksum=hashlib.sha256(chunk_str.encode("utf-8")).hexdigest(),
                )
            )
        if end >= length:
            break
        next_start = max(start + 1, end - overlap)
        start = next_start

    return slices
