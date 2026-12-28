"""Defense-in-depth upload validation for filenames, MIME types, magic bytes, and bounds."""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import struct
from dataclasses import dataclass
from typing import Any

import yaml
from pypdf import PdfReader

from gamut.ai.uploads.config import UploadLimits, get_upload_limits

_EXT_TO_KIND: dict[str, str] = {
    ".yaml": "yaml",
    ".yml": "yaml",
    ".json": "json",
    ".sarif": "sarif",
    ".md": "markdown",
    ".markdown": "markdown",
    ".txt": "text",
    ".log": "text",
    ".pdf": "pdf",
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".webp": "image",
}

_ALLOWED_DECLARED_MIMES: dict[str, frozenset[str]] = {
    "yaml": frozenset(
        {
            "",
            "text/yaml",
            "text/x-yaml",
            "application/yaml",
            "application/x-yaml",
            "text/plain",
            "application/octet-stream",
        }
    ),
    "json": frozenset(
        {"", "application/json", "text/json", "text/plain", "application/octet-stream"}
    ),
    "sarif": frozenset(
        {
            "",
            "application/sarif+json",
            "application/json",
            "text/json",
            "text/plain",
            "application/octet-stream",
        }
    ),
    "markdown": frozenset(
        {"", "text/markdown", "text/x-markdown", "text/plain", "application/octet-stream"}
    ),
    "text": frozenset({"", "text/plain", "text/x-log", "application/octet-stream"}),
    "pdf": frozenset({"", "application/pdf", "application/octet-stream"}),
    "image": frozenset(
        {"", "image/png", "image/jpeg", "image/jpg", "image/webp", "application/octet-stream"}
    ),
}

_IMAGE_EXT_TO_MIME: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}

_KIND_TO_DETECTED_MIME: dict[str, str] = {
    "yaml": "text/yaml",
    "json": "application/json",
    "sarif": "application/sarif+json",
    "markdown": "text/markdown",
    "text": "text/plain",
    "pdf": "application/pdf",
}

_SAFE_CHAR_RE = re.compile(r"[^A-Za-z0-9._ -]+")


class UploadValidationError(Exception):
    """Structured fail-closed upload validation error."""

    def __init__(self, code: str, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class ValidatedUpload:
    display_name: str
    media_kind: str
    declared_mime: str
    detected_mime: str
    size_bytes: int
    sha256: str
    raw_bytes: bytes
    text_content: str | None
    metadata: dict[str, Any]


def sanitize_filename(raw_name: str | None) -> str:
    """Strip path traversal, null bytes, and control characters from an uploaded filename."""
    if not raw_name:
        return "upload.txt"
    cleaned = raw_name.replace("\x00", "").replace("\\", "/")
    base = os.path.basename(cleaned).strip()
    base = _SAFE_CHAR_RE.sub("_", base).strip(". ")
    if not base or base in {".", ".."}:
        return "upload.txt"
    if len(base) > 160:
        stem, ext = os.path.splitext(base)
        base = f"{stem[: max(1, 160 - len(ext))]}{ext}"
    return base


def _parse_png_dimensions(data: bytes) -> tuple[int, int]:
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise UploadValidationError("INVALID_IMAGE", "Invalid PNG header.")
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def _parse_jpeg_dimensions(data: bytes) -> tuple[int, int]:
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        raise UploadValidationError("INVALID_IMAGE", "Invalid JPEG header.")
    idx = 2
    sof_markers = {
        0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
        0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF,
    }
    n = len(data)
    while idx < n - 1:
        if data[idx] != 0xFF:
            idx += 1
            continue
        while idx < n and data[idx] == 0xFF:
            idx += 1
        if idx >= n:
            break
        marker = data[idx]
        idx += 1
        if marker in (0xD8, 0xD9) or (0xD0 <= marker <= 0xD7):
            continue
        if idx + 2 > n:
            break
        seg_len = struct.unpack(">H", data[idx : idx + 2])[0]
        if seg_len < 2 or idx + seg_len > n:
            break
        if marker in sof_markers and seg_len >= 7:
            height, width = struct.unpack(">HH", data[idx + 3 : idx + 7])
            return width, height
        idx += seg_len
    raise UploadValidationError("INVALID_IMAGE", "Could not parse JPEG dimensions.")


def _parse_webp_dimensions(data: bytes) -> tuple[int, int]:
    if len(data) < 30 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        raise UploadValidationError("INVALID_IMAGE", "Invalid WebP header.")
    chunk_type = data[12:16]
    if chunk_type == b"VP8 " and len(data) >= 30:
        if data[23:26] != b"\x9d\x01\x2a":
            raise UploadValidationError("INVALID_IMAGE", "Invalid WebP VP8 frame.")
        w_raw, h_raw = struct.unpack("<HH", data[26:30])
        return w_raw & 0x3FFF, h_raw & 0x3FFF
    if chunk_type == b"VP8L" and len(data) >= 25:
        if data[20] != 0x2F:
            raise UploadValidationError("INVALID_IMAGE", "Invalid WebP VP8L frame.")
        bits = struct.unpack("<I", data[21:25])[0]
        width = (bits & 0x3FFF) + 1
        height = ((bits >> 14) & 0x3FFF) + 1
        return width, height
    if chunk_type == b"VP8X" and len(data) >= 30:
        w_minus_1 = int.from_bytes(data[24:27], "little")
        h_minus_1 = int.from_bytes(data[27:30], "little")
        return w_minus_1 + 1, h_minus_1 + 1
    raise UploadValidationError("INVALID_IMAGE", "Unsupported WebP chunk layout.")


def validate_upload_bytes(
    *,
    filename: str | None,
    declared_mime: str | None,
    data: bytes,
    limits: UploadLimits | None = None,
) -> ValidatedUpload:
    """Validate uploaded bytes by extension, MIME, magic bytes, parser, and size limits."""
    cfg = limits or get_upload_limits()
    display_name = sanitize_filename(filename)
    ext = os.path.splitext(display_name)[1].lower()
    if ext not in _EXT_TO_KIND:
        raise UploadValidationError(
            "UNSUPPORTED_FILE_TYPE",
            f"Unsupported file extension '{ext or '(none)'}'. Allowed: "
            + ", ".join(sorted(_EXT_TO_KIND)),
        )
    media_kind = _EXT_TO_KIND[ext]

    if not data:
        raise UploadValidationError("EMPTY_FILE", "Uploaded file is empty.")
    if len(data) > cfg.max_file_bytes:
        raise UploadValidationError(
            "FILE_TOO_LARGE",
            f"File exceeds maximum allowed size of {cfg.max_file_bytes} bytes.",
            status_code=413,
        )

    norm_mime = (declared_mime or "").split(";")[0].strip().lower()
    if norm_mime not in _ALLOWED_DECLARED_MIMES[media_kind]:
        raise UploadValidationError(
            "MIME_MISMATCH",
            f"Declared MIME type '{norm_mime}' is not allowed for '{ext}' files.",
        )

    sha256 = hashlib.sha256(data).hexdigest()

    if media_kind == "image":
        expected_mime = _IMAGE_EXT_TO_MIME[ext]
        if norm_mime and norm_mime != "application/octet-stream":
            if norm_mime == "image/jpg":
                norm_mime = "image/jpeg"
            if norm_mime != expected_mime:
                raise UploadValidationError(
                    "MIME_MISMATCH",
                    f"Image MIME '{norm_mime}' does not match extension '{ext}'.",
                )
        if expected_mime == "image/png":
            width, height = _parse_png_dimensions(data)
        elif expected_mime == "image/jpeg":
            width, height = _parse_jpeg_dimensions(data)
        else:
            width, height = _parse_webp_dimensions(data)
        if width <= 0 or height <= 0:
            raise UploadValidationError("INVALID_IMAGE", "Image dimensions must be positive.")
        if width * height > cfg.max_image_pixels:
            raise UploadValidationError(
                "IMAGE_TOO_LARGE",
                f"Image pixel count ({width * height}) exceeds limit ({cfg.max_image_pixels}).",
                status_code=413,
            )
        return ValidatedUpload(
            display_name=display_name,
            media_kind="image",
            declared_mime=norm_mime or expected_mime,
            detected_mime=expected_mime,
            size_bytes=len(data),
            sha256=sha256,
            raw_bytes=data,
            text_content=None,
            metadata={"width": width, "height": height},
        )

    if media_kind == "pdf":
        if not data.startswith(b"%PDF-"):
            raise UploadValidationError("INVALID_PDF", "File does not have a valid %PDF- header.")
        try:
            reader = PdfReader(io.BytesIO(data), strict=False)
            if reader.is_encrypted:
                raise UploadValidationError(
                    "PDF_ENCRYPTED", "Encrypted or password-protected PDFs are not supported."
                )
            page_count = len(reader.pages)
        except UploadValidationError:
            raise
        except Exception as exc:
            raise UploadValidationError("INVALID_PDF", f"Failed to parse PDF: {exc}") from exc
        if page_count > cfg.max_pdf_pages:
            raise UploadValidationError(
                "PDF_PAGE_LIMIT_EXCEEDED",
                f"PDF has {page_count} pages, exceeding limit of {cfg.max_pdf_pages}.",
                status_code=413,
            )
        return ValidatedUpload(
            display_name=display_name,
            media_kind="pdf",
            declared_mime=norm_mime or "application/pdf",
            detected_mime="application/pdf",
            size_bytes=len(data),
            sha256=sha256,
            raw_bytes=data,
            text_content=None,
            metadata={"page_count": page_count},
        )

    # Text-based formats: yaml, json, sarif, markdown, text
    if b"\x00" in data:
        raise UploadValidationError(
            "BINARY_CONTENT_IN_TEXT", "NUL bytes are not allowed in text files."
        )
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise UploadValidationError(
            "INVALID_TEXT_ENCODING", "Text files must be valid UTF-8."
        ) from exc

    metadata: dict[str, Any] = {"line_count": len(text.splitlines())}

    if media_kind in {"json", "sarif"}:
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise UploadValidationError(
                "INVALID_JSON", f"Invalid JSON syntax: {exc.msg}."
            ) from exc
        if media_kind == "sarif":
            if not isinstance(parsed, dict) or not isinstance(parsed.get("runs"), list):
                raise UploadValidationError(
                    "INVALID_SARIF", "SARIF file must be a JSON object containing a 'runs' list."
                )
            metadata["sarif_runs"] = len(parsed["runs"])
    elif media_kind == "yaml":
        try:
            parsed_yaml = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            raise UploadValidationError("INVALID_YAML", f"Invalid YAML syntax: {exc}") from exc
        if isinstance(parsed_yaml, dict):
            jobs = parsed_yaml.get("jobs")
            if isinstance(jobs, dict):
                metadata["job_count"] = len(jobs)

    return ValidatedUpload(
        display_name=display_name,
        media_kind=media_kind,
        declared_mime=norm_mime or _KIND_TO_DETECTED_MIME[media_kind],
        detected_mime=_KIND_TO_DETECTED_MIME[media_kind],
        size_bytes=len(data),
        sha256=sha256,
        raw_bytes=data,
        text_content=text,
        metadata=metadata,
    )
