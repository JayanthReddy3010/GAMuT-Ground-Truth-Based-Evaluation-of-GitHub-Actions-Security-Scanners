"""Stage D deterministic indexing pipeline for docs, features, and approved DB evidence."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from gamut.ai.embeddings import EmbeddingProvider, validate_embedding_vector
from gamut.ai.feature_registry import FEATURE_REGISTRY
from gamut.ai.service import redact_secrets
from gamut.config import PROJECT_ROOT
from gamut.db.models.execution import Execution, Finding
from gamut.db.models.ops import Experiment
from gamut.db.models.retrieval import AiRetrievalChunk
from gamut.db.models.scanner import Capability, Scanner
from gamut.db.models.workflow import Case, Variant, Workflow

MAX_CHUNK_CHARS = 1200
CHUNK_OVERLAP_CHARS = 150
EMBED_BATCH_SIZE = 32

_HOST_PATH_RE = re.compile(
    r"(?:/home/[^\s\"'`]+|/mnt/[a-zA-Z]/[^\s\"'`]+|[A-Za-z]:\\[^\s\"'`]+|\\\\wsl\$\\[^\s\"'`]+)"
)
_INDEX_GH_PREFIX_RE = re.compile(r"(?i)(?:gh[pousr]|github_pat)_[A-Za-z0-9_.]*")
_HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*$")


@dataclass(frozen=True)
class ChunkCandidate:
    chunk_id: str
    source_type: str
    source_id: str
    title: str
    section_path: str
    chunk_index: int
    content: str
    content_hash: str
    provenance: str
    part: str | None
    experiment_id: int | None
    workflow_id: int | None
    case_id: int | None
    finding_id: int | None
    scanner_id: int | None
    route: str | None
    metadata_json: dict[str, Any]


@dataclass(frozen=True)
class IndexRunSummary:
    total_candidates: int
    inserted: int
    updated: int
    unchanged: int
    deactivated: int
    embedded: int
    embedding_model: str | None


def sanitize_index_text(text: str) -> str:
    """Redact secrets, credential prefixes, and host paths from indexed text."""
    cleaned = redact_secrets(text)
    cleaned = _INDEX_GH_PREFIX_RE.sub("[REDACTED]", cleaned)
    cleaned = _HOST_PATH_RE.sub("<repo-path>", cleaned)
    return cleaned.strip()


def _compute_content_hash(
    *,
    title: str,
    section_path: str,
    content: str,
    provenance: str,
    route: str | None,
    metadata_json: dict[str, Any],
) -> str:
    payload = json.dumps(
        {
            "title": title,
            "section_path": section_path,
            "content": content,
            "provenance": provenance,
            "route": route,
            "metadata_json": metadata_json,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _split_bounded(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    text = text.strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]

    parts: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):
            split_at = text.rfind("\n\n", start, end)
            if split_at <= start + max_chars // 3:
                split_at = text.rfind("\n", start, end)
            if split_at <= start + max_chars // 3:
                split_at = text.rfind(" ", start, end)
            if split_at > start:
                end = split_at
        piece = text[start:end].strip()
        if piece:
            parts.append(piece)
        if end >= len(text):
            break
        start = max(end - CHUNK_OVERLAP_CHARS, start + 1)
    return parts


def chunk_markdown_document(
    *,
    rel_path: str,
    raw_text: str,
    route: str = "/about",
) -> list[ChunkCandidate]:
    """Deterministically chunk a Markdown document by headings and bounded size."""
    title = Path(rel_path).name
    headings: dict[int, str] = {}
    sections: list[tuple[str, str]] = []
    buf: list[str] = []
    current_section = title

    for line in raw_text.splitlines():
        m = _HEADING_RE.match(line)
        if m:
            if buf:
                body = "\n".join(buf).strip()
                if body:
                    sections.append((current_section, body))
                buf = []
            level = len(m.group(1))
            heading_text = sanitize_index_text(m.group(2))
            if level == 1 and title == Path(rel_path).name:
                title = heading_text
            headings[level] = heading_text
            for k in list(headings.keys()):
                if k > level:
                    del headings[k]
            current_section = " > ".join(headings[k] for k in sorted(headings.keys()))
        else:
            buf.append(line)

    if buf:
        body = "\n".join(buf).strip()
        if body:
            sections.append((current_section, body))

    candidates: list[ChunkCandidate] = []
    idx = 0
    for sec_path, body in sections:
        clean_body = sanitize_index_text(body)
        if not clean_body:
            continue
        for piece in _split_bounded(clean_body):
            meta = {"doc_path": rel_path}
            chash = _compute_content_hash(
                title=title,
                section_path=sec_path,
                content=piece,
                provenance="documentation",
                route=route,
                metadata_json=meta,
            )
            candidates.append(
                ChunkCandidate(
                    chunk_id=f"doc:{rel_path}:{idx}",
                    source_type="documentation",
                    source_id=rel_path,
                    title=title[:512],
                    section_path=sec_path[:512],
                    chunk_index=idx,
                    content=piece,
                    content_hash=chash,
                    provenance="documentation",
                    part="reference",
                    experiment_id=None,
                    workflow_id=None,
                    case_id=None,
                    finding_id=None,
                    scanner_id=None,
                    route=route,
                    metadata_json=meta,
                )
            )
            idx += 1
    return candidates


def collect_documentation_chunks(repo_root: Path = PROJECT_ROOT) -> list[ChunkCandidate]:
    """Collect chunks from the explicit documentation allowlist (README.md + docs/*.md)."""
    repo_resolved = repo_root.resolve()
    allowlisted: list[Path] = []
    readme = repo_root / "README.md"
    if (
        readme.is_file()
        and not readme.is_symlink()
        and readme.resolve().is_relative_to(repo_resolved)
    ):
        allowlisted.append(readme)
    docs_dir = repo_root / "docs"
    if docs_dir.is_dir() and not docs_dir.is_symlink():
        for p in sorted(docs_dir.glob("*.md")):
            # Exclude internal stage reports case-insensitively before reading
            if p.name.upper().startswith("STAGE_"):
                continue
            if p.is_symlink() or not p.is_file():
                continue
            if not p.resolve().is_relative_to(repo_resolved):
                continue
            allowlisted.append(p)

    chunks: list[ChunkCandidate] = []
    for path in allowlisted:
        rel_path = path.relative_to(repo_root).as_posix()
        raw = path.read_text(encoding="utf-8", errors="replace")
        chunks.extend(chunk_markdown_document(rel_path=rel_path, raw_text=raw))
    return chunks


def collect_feature_registry_chunks() -> list[ChunkCandidate]:
    """Collect deterministic chunks from the verified UI feature registry."""
    chunks: list[ChunkCandidate] = []
    for dash_id in sorted(FEATURE_REGISTRY.keys()):
        spec = FEATURE_REGISTRY[dash_id]
        content = sanitize_index_text(
            f"{spec.title} ({spec.route})\n"
            f"Summary: {spec.summary}\n"
            f"Controls: {'; '.join(spec.controls)}\n"
            f"Methodology: {' '.join(spec.methodology_notes)}"
        )
        meta = {"dashboard_id": dash_id}
        chash = _compute_content_hash(
            title=spec.title,
            section_path=f"Dashboard > {spec.title}",
            content=content,
            provenance="app_feature",
            route=spec.route,
            metadata_json=meta,
        )
        chunks.append(
            ChunkCandidate(
                chunk_id=f"feature:{dash_id}:0",
                source_type="feature_registry",
                source_id=dash_id,
                title=spec.title,
                section_path=f"Dashboard > {spec.title}",
                chunk_index=0,
                content=content,
                content_hash=chash,
                provenance="app_feature",
                part="reference",
                experiment_id=None,
                workflow_id=None,
                case_id=None,
                finding_id=None,
                scanner_id=None,
                route=spec.route,
                metadata_json=meta,
            )
        )
    return chunks


def collect_scanner_chunks(db: Session) -> list[ChunkCandidate]:
    """Collect scanner & capability summary chunks (never mutates scanner tables)."""
    scanners = db.scalars(select(Scanner).order_by(Scanner.id.asc())).all()
    caps = db.scalars(
        select(Capability).order_by(Capability.scanner_id.asc(), Capability.weakness_class.asc())
    ).all()
    caps_by_scanner: dict[int, list[Capability]] = {}
    for c in caps:
        caps_by_scanner.setdefault(c.scanner_id, []).append(c)

    chunks: list[ChunkCandidate] = []
    for sc in scanners:
        cap_lines = [
            f"{c.weakness_class}: {c.level} (rules={len(c.rule_ids or [])})"
            for c in caps_by_scanner.get(sc.id, [])
        ]
        content = sanitize_index_text(
            f"Scanner {sc.name} (version {sc.version}, adapter {sc.adapter_version}).\n"
            f"Capabilities: {', '.join(cap_lines) if cap_lines else 'none recorded'}."
        )
        meta = {"scanner_name": sc.name, "scanner_id": sc.id}
        chash = _compute_content_hash(
            title=f"Scanner {sc.name}",
            section_path="Scanners > Capabilities",
            content=content,
            provenance="app_feature",
            route="/scanners",
            metadata_json=meta,
        )
        chunks.append(
            ChunkCandidate(
                chunk_id=f"scanner:{sc.id}:0",
                source_type="scanner_capability",
                source_id=str(sc.id),
                title=f"Scanner {sc.name}",
                section_path="Scanners > Capabilities",
                chunk_index=0,
                content=content,
                content_hash=chash,
                provenance="app_feature",
                part="reference",
                experiment_id=None,
                workflow_id=None,
                case_id=None,
                finding_id=None,
                scanner_id=sc.id,
                route="/scanners",
                metadata_json=meta,
            )
        )
    return chunks


def collect_approved_db_chunks(
    db: Session,
    *,
    max_workflows: int = 300,
    max_cases: int = 300,
    max_findings: int = 500,
) -> list[ChunkCandidate]:
    """Collect approved Part A / Part B / Lab workflow, case, and finding summaries.

    Strictly excludes `upload` provenance and `unknown` workflows.
    """
    chunks: list[ChunkCandidate] = []

    # Identify any workflow IDs associated with upload experiments so they are never indexed.
    upload_wf_ids = set(
        db.scalars(
            select(Variant.workflow_id)
            .join(Execution, Execution.variant_id == Variant.id)
            .join(Experiment, Experiment.id == Execution.experiment_id)
            .where(Experiment.source == "upload")
        ).all()
    )

    workflows = db.scalars(
        select(Workflow)
        .where(Workflow.part.in_(("A", "B")))
        .order_by(Workflow.id.asc())
        .limit(max_workflows)
    ).all()
    for wf in workflows:
        if wf.id in upload_wf_ids:
            continue
        prov = "part_a_benchmark" if wf.part == "A" else "part_b_corpus"
        route = "/benchmark" if wf.part == "A" else "/corpus"
        cats = ", ".join(wf.categories or []) or "none"
        content = sanitize_index_text(
            f"Workflow #{wf.id} (Part {wf.part}): repo={wf.source_repo or 'unknown'}, "
            f"archetype={wf.archetype or 'unknown'}, eligibility={wf.eligibility or 'unknown'}, "
            f"categories=[{cats}], valid={wf.valid}."
        )
        meta = {
            "workflow_id": wf.id,
            "part": wf.part,
            "archetype": wf.archetype,
            "categories": list(wf.categories or []),
        }
        title = f"Workflow #{wf.id} (Part {wf.part})"
        chash = _compute_content_hash(
            title=title,
            section_path=f"Part {wf.part} > Workflows",
            content=content,
            provenance=prov,
            route=route,
            metadata_json=meta,
        )
        chunks.append(
            ChunkCandidate(
                chunk_id=f"workflow:{wf.id}:0",
                source_type="workflow_summary",
                source_id=str(wf.id),
                title=title,
                section_path=f"Part {wf.part} > Workflows",
                chunk_index=0,
                content=content,
                content_hash=chash,
                provenance=prov,
                part=wf.part,
                experiment_id=None,
                workflow_id=wf.id,
                case_id=None,
                finding_id=None,
                scanner_id=None,
                route=route,
                metadata_json=meta,
            )
        )

    # Approved Part A Cases
    case_rows = db.execute(
        select(Case, Workflow)
        .join(Workflow, Workflow.id == Case.workflow_id)
        .where(Workflow.part == "A")
        .order_by(Case.id.asc())
        .limit(max_cases)
    ).all()
    for case, wf in case_rows:
        if wf.id in upload_wf_ids:
            continue
        content = sanitize_index_text(
            f"Case #{case.id} on Workflow #{wf.id}: weakness_class={case.weakness_class}, "
            f"operator={case.operator_id}, review_status={case.review_status}, "
            f"lines={case.line_start}-{case.line_end}. {case.explanation[:300]}"
        )
        meta = {
            "case_id": case.id,
            "workflow_id": wf.id,
            "weakness_class": case.weakness_class,
            "operator_id": case.operator_id,
        }
        title = f"Case #{case.id} ({case.weakness_class})"
        chash = _compute_content_hash(
            title=title,
            section_path="Part A > Cases",
            content=content,
            provenance="part_a_benchmark",
            route="/benchmark",
            metadata_json=meta,
        )
        chunks.append(
            ChunkCandidate(
                chunk_id=f"case:{case.id}:0",
                source_type="case_summary",
                source_id=str(case.id),
                title=title,
                section_path="Part A > Cases",
                chunk_index=0,
                content=content,
                content_hash=chash,
                provenance="part_a_benchmark",
                part="A",
                experiment_id=None,
                workflow_id=wf.id,
                case_id=case.id,
                finding_id=None,
                scanner_id=None,
                route="/benchmark",
                metadata_json=meta,
            )
        )

    # Approved non-upload Findings
    finding_rows = db.execute(
        select(Finding, Execution, Experiment, Variant, Workflow, Scanner)
        .join(Execution, Execution.id == Finding.execution_id)
        .join(Experiment, Experiment.id == Execution.experiment_id)
        .join(Variant, Variant.id == Execution.variant_id)
        .join(Workflow, Workflow.id == Variant.workflow_id)
        .join(Scanner, Scanner.id == Execution.scanner_id)
        .where(Experiment.source != "upload")
        .where(Workflow.part.in_(("A", "B")))
        .order_by(Finding.id.asc())
        .limit(max_findings)
    ).all()
    for f, _ex, exp, var, wf, sc in finding_rows:
        if wf.id in upload_wf_ids:
            continue
        if exp.source == "interactive":
            prov = "interactive_lab"
            route = "/lab/operator"
        elif wf.part == "A" or (exp.manifest or {}).get("part") != "B":
            prov = "part_a_benchmark"
            route = "/benchmark"
        else:
            prov = "part_b_corpus"
            route = "/corpus"
        msg = sanitize_index_text((f.message or "")[:400])
        content = sanitize_index_text(
            f"Finding #{f.id} by {sc.name} on Workflow #{wf.id} (Variant #{var.id}, "
            f"Experiment #{exp.id}): rule={f.rule_id}, class={f.mapped_class or 'unmapped'}, "
            f"severity={f.severity}, lines={f.line_start}-{f.line_end}. Message: {msg}"
        )
        meta = {
            "finding_id": f.id,
            "scanner_name": sc.name,
            "rule_id": f.rule_id,
            "weakness_class": f.mapped_class,
        }
        title = f"Finding #{f.id} ({sc.name}: {f.rule_id})"
        chash = _compute_content_hash(
            title=title,
            section_path=f"{sc.name} > {f.mapped_class or 'findings'}",
            content=content,
            provenance=prov,
            route=route,
            metadata_json=meta,
        )
        chunks.append(
            ChunkCandidate(
                chunk_id=f"finding:{f.id}:0",
                source_type="finding_summary",
                source_id=str(f.id),
                title=title[:512],
                section_path=f"{sc.name} > {f.mapped_class or 'findings'}"[:512],
                chunk_index=0,
                content=content,
                content_hash=chash,
                provenance=prov,
                part=wf.part,
                experiment_id=exp.id,
                workflow_id=wf.id,
                case_id=None,
                finding_id=f.id,
                scanner_id=sc.id,
                route=route,
                metadata_json=meta,
            )
        )

    return chunks


def index_retrieval_corpus(
    db: Session,
    *,
    repo_root: Path = PROJECT_ROOT,
    include_docs: bool = True,
    include_features: bool = True,
    include_scanners: bool = True,
    include_db_records: bool = True,
    embedding_provider: EmbeddingProvider | None = None,
    max_workflows: int = 300,
    max_cases: int = 300,
    max_findings: int = 500,
) -> IndexRunSummary:
    """Idempotently index allowlisted docs, features, and approved DB summaries."""
    candidates: list[ChunkCandidate] = []
    indexed_source_types: set[str] = set()

    if include_docs:
        indexed_source_types.add("documentation")
        candidates.extend(collect_documentation_chunks(repo_root))
    if include_features:
        indexed_source_types.add("feature_registry")
        candidates.extend(collect_feature_registry_chunks())
    if include_scanners:
        indexed_source_types.add("scanner_capability")
        candidates.extend(collect_scanner_chunks(db))
    if include_db_records:
        indexed_source_types.update({"workflow_summary", "case_summary", "finding_summary"})
        candidates.extend(
            collect_approved_db_chunks(
                db,
                max_workflows=max_workflows,
                max_cases=max_cases,
                max_findings=max_findings,
            )
        )

    existing_rows = {
        row.chunk_id: row
        for row in db.scalars(
            select(AiRetrievalChunk).where(
                AiRetrievalChunk.source_type.in_(sorted(indexed_source_types))
            )
        ).all()
    }

    seen_ids: set[str] = set()
    to_embed: list[tuple[AiRetrievalChunk, str]] = []
    inserted = 0
    updated = 0
    unchanged = 0
    embed_model = embedding_provider.model_name if embedding_provider is not None else None

    for cand in candidates:
        seen_ids.add(cand.chunk_id)
        row = existing_rows.get(cand.chunk_id)
        if row is None:
            row = AiRetrievalChunk(
                chunk_id=cand.chunk_id,
                source_type=cand.source_type,
                source_id=cand.source_id,
                title=cand.title,
                section_path=cand.section_path,
                chunk_index=cand.chunk_index,
                content=cand.content,
                content_hash=cand.content_hash,
                provenance=cand.provenance,
                part=cand.part,
                experiment_id=cand.experiment_id,
                workflow_id=cand.workflow_id,
                case_id=cand.case_id,
                finding_id=cand.finding_id,
                scanner_id=cand.scanner_id,
                route=cand.route,
                metadata_json=cand.metadata_json,
                active=True,
            )
            db.add(row)
            inserted += 1
            if embedding_provider is not None:
                to_embed.append((row, f"{cand.title}\n{cand.section_path}\n{cand.content}"))
        else:
            content_changed = row.content_hash != cand.content_hash
            reactivated = not row.active
            needs_embed = (
                embedding_provider is not None
                and (
                    content_changed
                    or row.embedding is None
                    or row.embedding_model != embed_model
                )
            )
            if content_changed or reactivated:
                row.source_type = cand.source_type
                row.source_id = cand.source_id
                row.title = cand.title
                row.section_path = cand.section_path
                row.chunk_index = cand.chunk_index
                row.content = cand.content
                row.content_hash = cand.content_hash
                row.provenance = cand.provenance
                row.part = cand.part
                row.experiment_id = cand.experiment_id
                row.workflow_id = cand.workflow_id
                row.case_id = cand.case_id
                row.finding_id = cand.finding_id
                row.scanner_id = cand.scanner_id
                row.route = cand.route
                row.metadata_json = cand.metadata_json
                row.active = True
                if content_changed and embedding_provider is None:
                    row.embedding = None
                    row.embedding_model = None
                    row.embedding_dim = None
                updated += 1
            else:
                unchanged += 1
            if needs_embed:
                to_embed.append((row, f"{cand.title}\n{cand.section_path}\n{cand.content}"))

    deactivated = 0
    for chunk_id, row in existing_rows.items():
        if chunk_id not in seen_ids and row.active:
            row.active = False
            deactivated += 1

    embedded = 0
    if embedding_provider is not None and to_embed:
        for i in range(0, len(to_embed), EMBED_BATCH_SIZE):
            batch = to_embed[i : i + EMBED_BATCH_SIZE]
            vecs = embedding_provider.embed_texts([txt for _, txt in batch])
            for (row, _), vec in zip(batch, vecs, strict=True):
                clean_vec = validate_embedding_vector(vec)
                row.embedding = clean_vec
                row.embedding_model = embed_model
                row.embedding_dim = len(clean_vec)
                embedded += 1

    db.flush()
    return IndexRunSummary(
        total_candidates=len(candidates),
        inserted=inserted,
        updated=updated,
        unchanged=unchanged,
        deactivated=deactivated,
        embedded=embedded,
        embedding_model=embed_model,
    )
