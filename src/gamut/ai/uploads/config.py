"""Configuration and bounded limits for Stage E session-scoped uploads."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _env_int(name: str, default: int, *, minimum: int = 1) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        parsed = int(raw.strip())
    except ValueError:
        return default
    return max(minimum, parsed)


def _default_upload_root() -> Path:
    override = os.getenv("GAMUT_UPLOAD_DIR", "").strip()
    if override:
        return Path(override).resolve()
    repo_root = Path(__file__).resolve().parents[4]
    return (repo_root / ".gamut_run" / "ai_uploads").resolve()


@dataclass(frozen=True)
class UploadLimits:
    max_file_bytes: int = 5 * 1024 * 1024
    max_session_bytes: int = 20 * 1024 * 1024
    max_files_per_session: int = 10
    max_extracted_chars: int = 120_000
    max_pdf_pages: int = 30
    max_chunks_per_file: int = 40
    max_image_pixels: int = 16_000_000
    session_ttl_minutes: int = 120
    upload_root: Path = Path(".gamut_run/ai_uploads")


def get_upload_limits() -> UploadLimits:
    """Return configured upload bounds from environment variables."""
    return UploadLimits(
        max_file_bytes=_env_int("GAMUT_UPLOAD_MAX_FILE_BYTES", 5 * 1024 * 1024, minimum=1024),
        max_session_bytes=_env_int(
            "GAMUT_UPLOAD_MAX_SESSION_BYTES", 20 * 1024 * 1024, minimum=1024
        ),
        max_files_per_session=_env_int("GAMUT_UPLOAD_MAX_FILES_PER_SESSION", 10, minimum=1),
        max_extracted_chars=_env_int("GAMUT_UPLOAD_MAX_EXTRACTED_CHARS", 120_000, minimum=500),
        max_pdf_pages=_env_int("GAMUT_UPLOAD_MAX_PDF_PAGES", 30, minimum=1),
        max_chunks_per_file=_env_int("GAMUT_UPLOAD_MAX_CHUNKS_PER_FILE", 40, minimum=1),
        max_image_pixels=_env_int("GAMUT_UPLOAD_MAX_IMAGE_PIXELS", 16_000_000, minimum=1024),
        session_ttl_minutes=_env_int("GAMUT_UPLOAD_SESSION_TTL_MINUTES", 120, minimum=1),
        upload_root=_default_upload_root(),
    )
