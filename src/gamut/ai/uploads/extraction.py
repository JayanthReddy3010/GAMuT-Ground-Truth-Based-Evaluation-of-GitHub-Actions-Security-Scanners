"""Safe bounded document extraction and chunking for Stage E uploads."""

from __future__ import annotations

import hashlib
import io
import json
import re
from dataclasses import dataclass
from typing import Any

import yaml
from pypdf import PdfReader

from gamut.ai.service import redact_secrets
from gamut.ai.uploads.config import UploadLimits, get_upload_limits
from gamut.ai.uploads.validation import ValidatedUpload

_MD_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_CHUNK_TARGET_CHARS = 1800
_CHUNK_OVERLAP_CHARS = 200


@dataclass(frozen=True)
class ExtractedChunk:
    chunk_index: int
    location_label: str
    content: str
    content_hash: str


@dataclass(frozen=True)
class ExtractionResult:
    chunks: list[ExtractedChunk]
    extracted_chars: int
    warning: str | None = None


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _split_bounded(
    text: str,
    *,
    location_prefix: str,
    max_chunk_chars: int = _CHUNK_TARGET_CHARS,
    overlap: int = _CHUNK_OVERLAP_CHARS,
) -> list[tuple[str, str]]:
    cleaned = redact_secrets(text).strip()
    if not cleaned:
        return []
    if len(cleaned) <= max_chunk_chars:
        return [(location_prefix, cleaned)]

    parts: list[tuple[str, str]] = []
    start = 0
    part_no = 1
    n = len(cleaned)
    while start < n:
        end = min(n, start + max_chunk_chars)
        if end < n:
            nl = cleaned.rfind("\n", start + max(200, max_chunk_chars // 2), end)
            if nl > start:
                end = nl
        segment = cleaned[start:end].strip()
        if segment:
            parts.append((f"{location_prefix} (part {part_no})", segment))
            part_no += 1
        if end >= n:
            break
        start = max(start + 1, end - overlap)
    return parts


def _extract_pdf(
    raw_bytes: bytes, limits: UploadLimits
) -> tuple[list[tuple[str, str]], str | None]:
    reader = PdfReader(io.BytesIO(raw_bytes), strict=False)
    sections: list[tuple[str, str]] = []
    total_chars = 0
    for idx, page in enumerate(reader.pages[: limits.max_pdf_pages], start=1):
        try:
            page_text = (page.extract_text() or "").strip()
        except Exception:
            page_text = ""
        if not page_text:
            continue
        remaining = limits.max_extracted_chars - total_chars
        if remaining <= 0:
            break
        if len(page_text) > remaining:
            page_text = page_text[:remaining]
        total_chars += len(page_text)
        sections.extend(_split_bounded(page_text, location_prefix=f"page {idx}"))
    if not sections:
        return [], (
            "No extractable text was found in this PDF (it may be scanned or image-only; "
            "OCR is not enabled)."
        )
    return sections, None


def _extract_yaml(text: str) -> list[tuple[str, str]]:
    try:
        parsed = yaml.safe_load(text)
    except yaml.YAMLError:
        parsed = None
    sections: list[tuple[str, str]] = []
    if isinstance(parsed, dict) and isinstance(parsed.get("jobs"), dict):
        top_summary = {k: v for k, v in parsed.items() if k != "jobs"}
        if top_summary:
            top_txt = yaml.safe_dump(top_summary, sort_keys=False)
            sections.extend(_split_bounded(top_txt, location_prefix="workflow:header"))
        for job_id, job_body in parsed["jobs"].items():
            job_txt = yaml.safe_dump({str(job_id): job_body}, sort_keys=False)
            sections.extend(_split_bounded(job_txt, location_prefix=f"job:{job_id}"))
    if not sections:
        sections = _split_bounded(text, location_prefix="yaml")
    return sections


def _extract_sarif(text: str) -> list[tuple[str, str]]:
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return _split_bounded(text, location_prefix="sarif")
    sections: list[tuple[str, str]] = []
    runs = parsed.get("runs") if isinstance(parsed, dict) else None
    if isinstance(runs, list):
        for r_idx, run in enumerate(runs, start=1):
            if not isinstance(run, dict):
                continue
            tool_name = (
                run.get("tool", {}).get("driver", {}).get("name")
                if isinstance(run.get("tool"), dict)
                else None
            ) or f"run_{r_idx}"
            results = run.get("results") or []
            if not isinstance(results, list) or not results:
                sections.extend(
                    _split_bounded(
                        json.dumps({"tool": tool_name, "results_count": 0}, indent=2),
                        location_prefix=f"sarif:run:{r_idx}:{tool_name}",
                    )
                )
                continue
            batch: list[Any] = []
            batch_start = 1
            for f_idx, res in enumerate(results, start=1):
                batch.append(res)
                rendered = json.dumps(batch, indent=2)
                if len(rendered) >= _CHUNK_TARGET_CHARS or f_idx == len(results):
                    sections.extend(
                        _split_bounded(
                            rendered,
                            location_prefix=f"sarif:{tool_name}:results {batch_start}-{f_idx}",
                        )
                    )
                    batch = []
                    batch_start = f_idx + 1
    return sections or _split_bounded(text, location_prefix="sarif")


def _extract_markdown(text: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, str]] = []
    current_heading = "document"
    buf: list[str] = []
    for line in text.splitlines():
        m = _MD_HEADING_RE.match(line)
        if m:
            if buf:
                sections.extend(
                    _split_bounded("\n".join(buf), location_prefix=f"section:{current_heading}")
                )
                buf = []
            current_heading = m.group(2).strip()[:120]
            buf.append(line)
        else:
            buf.append(line)
    if buf:
        sections.extend(
            _split_bounded("\n".join(buf), location_prefix=f"section:{current_heading}")
        )
    return sections


def extract_document_chunks(
    validated: ValidatedUpload,
    *,
    limits: UploadLimits | None = None,
) -> ExtractionResult:
    """Extract bounded, secret-redacted chunks from a validated non-image upload."""
    cfg = limits or get_upload_limits()
    if validated.media_kind == "image":
        return ExtractionResult(chunks=[], extracted_chars=0, warning=None)

    warning: str | None = None
    if validated.media_kind == "pdf":
        raw_sections, warning = _extract_pdf(validated.raw_bytes, cfg)
    else:
        text = (validated.text_content or "")[: cfg.max_extracted_chars]
        if validated.media_kind == "yaml":
            raw_sections = _extract_yaml(text)
        elif validated.media_kind == "sarif":
            raw_sections = _extract_sarif(text)
        elif validated.media_kind == "markdown":
            raw_sections = _extract_markdown(text)
        elif validated.media_kind == "json":
            raw_sections = _split_bounded(text, location_prefix="json")
        else:
            raw_sections = _split_bounded(text, location_prefix="text")

    chunks: list[ExtractedChunk] = []
    total_chars = 0
    for idx, (loc, body) in enumerate(raw_sections[: cfg.max_chunks_per_file]):
        remaining = cfg.max_extracted_chars - total_chars
        if remaining <= 0:
            break
        trimmed = body[:remaining]
        total_chars += len(trimmed)
        chunks.append(
            ExtractedChunk(
                chunk_index=idx,
                location_label=loc[:250],
                content=trimmed,
                content_hash=_hash_text(trimmed),
            )
        )

    if len(raw_sections) > cfg.max_chunks_per_file and warning is None:
        warning = (
            f"Document was truncated to {cfg.max_chunks_per_file} chunks "
            f"({cfg.max_extracted_chars} extracted characters max)."
        )

    return ExtractionResult(chunks=chunks, extracted_chars=total_chars, warning=warning)
