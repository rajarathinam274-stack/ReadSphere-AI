"""Bounded EPUB-to-plain-text ingestion; no archive files are extracted to disk."""

from __future__ import annotations

import io
import posixpath
from urllib.parse import unquote, urlsplit
from zipfile import BadZipFile, ZipFile

from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException

from app.services.html_text import html_to_text

MAX_UPLOAD = 20 * 1024 * 1024
MAX_UNCOMPRESSED = 50 * 1024 * 1024
MAX_ENTRY = 5 * 1024 * 1024


class EpubError(ValueError):
    pass


def parse_epub(data: bytes) -> list[tuple[str, str]]:
    if len(data) > MAX_UPLOAD:
        raise EpubError("EPUB exceeds the 20 MB upload limit.")
    try:
        with ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            if len(entries) > 2000 or sum(i.file_size for i in entries) > MAX_UNCOMPRESSED:
                raise EpubError("EPUB is too large when unpacked.")
            if any(i.file_size > MAX_ENTRY or i.flag_bits & 1 for i in entries):
                raise EpubError("EPUB contains an oversized or encrypted file.")
            names = [i.filename for i in entries]
            if len(names) != len(set(names)):
                raise EpubError("EPUB contains duplicate paths.")
            if archive.read("mimetype") != b"application/epub+zip":
                raise EpubError("Invalid EPUB mimetype.")
            container = ET.fromstring(archive.read("META-INF/container.xml"))
            rootfile = container.find(".//{*}rootfile")
            if rootfile is None:
                raise EpubError("EPUB package not found.")
            package_path = rootfile.attrib["full-path"]
            if package_path.startswith("/") or ".." in package_path.split("/"):
                raise EpubError("Invalid EPUB package path.")
            package = ET.fromstring(archive.read(package_path))
            manifest = {
                item.attrib.get("id"): item for item in package.findall(".//{*}manifest/{*}item")
            }
            chapters = []
            for itemref in package.findall(".//{*}spine/{*}itemref"):
                if itemref.attrib.get("linear") == "no":
                    continue
                item = manifest.get(itemref.attrib.get("idref"))
                if item is None or item.attrib.get("media-type") not in {
                    "application/xhtml+xml",
                    "text/html",
                }:
                    raise EpubError("Unsupported or missing spine item.")
                href = unquote(item.attrib.get("href", ""))
                parsed = urlsplit(href)
                if parsed.scheme or parsed.netloc or parsed.query or parsed.path.startswith("/"):
                    raise EpubError("External EPUB resources are not supported.")
                path = posixpath.normpath(
                    posixpath.join(posixpath.dirname(package_path), parsed.path)
                )
                if path == ".." or path.startswith("../"):
                    raise EpubError("Invalid EPUB resource path.")
                text = html_to_text(archive.read(path).decode("utf-8-sig"))
                if text:
                    title = text.splitlines()[0][:300] or f"Chapter {len(chapters) + 1}"
                    chapters.append((title, text))
            if not chapters:
                raise EpubError("EPUB has no readable text chapters.")
            return chapters
    except EpubError:
        raise
    except (
        BadZipFile,
        KeyError,
        ValueError,
        UnicodeError,
        ET.ParseError,
        DefusedXmlException,
        RuntimeError,
    ) as exc:
        raise EpubError("Invalid or unsupported EPUB file.") from exc
