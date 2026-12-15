"""Part B batch scanning, repo-shaped input, attribution, and failure recovery (§8.2, §24)."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from gamut.db.models import (
    Execution,
    Experiment,
    Finding,
    Job,
    Scanner,
    Variant,
    Workflow,
)
from gamut.part_b.corpus import redact_secrets
from gamut.scanners.adapters import _scanner_invocation, verify_semgrep_rules_manifest
from gamut.scanners.docker_runner import run_docker_scanner
from gamut.scanners.models import ExecutionConfig, NormalisedFinding, ScannerSpec
from gamut.scanners.normalise import normalise_scanner_output
from gamut.scanners.registry import (
    DEFAULT_LOCK_PATH,
    DEFAULT_MAPPINGS_DIR,
    DEFAULT_SEMGREP_RULES_DIR,
    DEFAULT_TIMEOUTS,
    load_scanners_lock,
)
from gamut.scanners.status import classify_scanner_status
from gamut.scanners.workspace import PreparedWorkspace

TERMINAL_OK_STATUSES = (
    "completed_with_findings",
    "completed_zero_findings",
    "unsupported",
    "skipped",
)


@dataclass(frozen=True)
class BatchItem:
    """Single Part B workflow/variant item in a scanner batch."""

    workflow_id: int
    variant_id: int
    input_hash: str
    storage_path: Path
    expected_file: str


@dataclass(frozen=True)
class PartBBatchResult:
    """Structured result for a Part B batch or mini-repo scanner run."""

    scanner: str
    scanner_version: str
    image_digest: str
    config_hash: str
    status: str
    exit_code: int | None
    runtime_ms: int
    files_analysed: int
    raw_output_hash: str
    findings: tuple[NormalisedFinding, ...] = ()
    error: str | None = None


def prepare_part_b_batch_workspace(
    items: list[BatchItem],
    input_shape: str,
) -> tuple[Path, dict[str, int]]:
    """Build an isolated read-only workspace for a Part B batch or single mini-repo."""
    root = Path(tempfile.mkdtemp(prefix="gamut_partb_ws_"))
    root.chmod(0o755)
    wf_dir = root / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    (root / ".github").chmod(0o755)
    wf_dir.chmod(0o755)
    name_to_wf: dict[str, int] = {}

    for item in items:
        fname = f"wf_{item.workflow_id}.yml"
        rel = f".github/workflows/{fname}"
        dest = wf_dir / fname
        dest.write_text(item.storage_path.read_text(encoding="utf-8"), encoding="utf-8")
        dest.chmod(0o644)
        name_to_wf[rel] = item.workflow_id
        name_to_wf[fname] = item.workflow_id

    if input_shape == "repo":
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        subprocess.run(["git", "config", "user.email", "gamut@localhost"], cwd=root, check=True)
        subprocess.run(["git", "config", "user.name", "gamut"], cwd=root, check=True)
        subprocess.run(["git", "add", "."], cwd=root, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=root, check=True)

    return root, name_to_wf


def split_findings_by_workflow(
    findings: list[NormalisedFinding],
    name_to_wf: dict[str, int],
    default_workflow_id: int | None = None,
) -> dict[int, list[NormalisedFinding]]:
    """Attribute batch scanner findings back to their owning workflow_id."""
    grouped: dict[int, list[NormalisedFinding]] = {}
    for f in findings:
        raw_file = (f.file or "").strip()
        if raw_file.startswith("./"):
            raw_file = raw_file[2:]
        elif raw_file.startswith("/"):
            raw_file = raw_file.lstrip("/")
        wf_id = name_to_wf.get(raw_file)
        if wf_id is None:
            basename = Path(raw_file).name
            wf_id = name_to_wf.get(basename, default_workflow_id)
        if wf_id is not None:
            grouped.setdefault(wf_id, []).append(f)
    return grouped


def run_scanner_on_part_b_items(
    spec: ScannerSpec,
    items: list[BatchItem],
    *,
    raw_output_dir: Path,
    semgrep_rules_dir: Path | None = None,
    mappings_dir: Path | None = None,
    lock_path: Path | None = None,
) -> tuple[PartBBatchResult, dict[int, list[NormalisedFinding]], Path]:
    """Execute one frozen scanner over a batch (or single mini-repo for repo-shaped scanners)."""
    if spec.name == "semgrep" and not verify_semgrep_rules_manifest(semgrep_rules_dir, lock_path):
        raise RuntimeError("Vendored Semgrep rules failed manifest verification")

    ws_root, name_to_wf = prepare_part_b_batch_workspace(items, spec.input_shape)
    try:
        primary_rel = (
            f".github/workflows/wf_{items[0].workflow_id}.yml"
            if spec.input_shape == "file" and len(items) == 1
            else ".github/workflows"
        )
        if spec.input_shape == "file" and len(items) > 1:
            # Directory-batched invocation for file/dir scanners
            work_mount = f"{ws_root}:/work:ro"
            if spec.name == "zizmor":
                mounts, args = (
                    (work_mount,),
                    (
                        "--offline",
                        "--persona=regular",
                        "--format",
                        "json",
                        "/work/.github/workflows",
                    ),
                )
            elif spec.name == "actionlint":
                mounts, args = (
                    (work_mount,),
                    (
                        "-format",
                        "{{json .}}",
                        *[f"/work/.github/workflows/wf_{i.workflow_id}.yml" for i in items],
                    ),
                )
            elif spec.name == "semgrep":
                rdir = semgrep_rules_dir or DEFAULT_SEMGREP_RULES_DIR
                mounts = (work_mount, f"{rdir}:/rules:ro")
                args = (
                    "--config",
                    "/rules",
                    "--json",
                    "--no-git-ignore",
                    "/work/.github/workflows",
                )
            elif spec.name == "gitleaks":
                mounts, args = (
                    (work_mount,),
                    (
                        "detect",
                        "--source",
                        "/work/.github/workflows",
                        "--no-git",
                        "--report-format",
                        "json",
                        "--report-path",
                        "-",
                    ),
                )
            elif spec.name == "octoscan":
                mounts, args = (work_mount,), ("scan", "--format", "json", "/work/.github/workflows")
            else:
                mounts, args = _scanner_invocation(
                    spec,
                    PreparedWorkspace(
                        root=ws_root,
                        primary_rel_path=primary_rel,
                        primary_host_path=ws_root / primary_rel,
                        input_hash=items[0].input_hash,
                        files_count=len(items),
                        is_repo=(spec.input_shape == "repo"),
                    ),
                    semgrep_rules_dir or DEFAULT_SEMGREP_RULES_DIR,
                )
        else:
            mounts, args = _scanner_invocation(
                spec,
                PreparedWorkspace(
                    root=ws_root,
                    primary_rel_path=primary_rel,
                    primary_host_path=ws_root / primary_rel,
                    input_hash=items[0].input_hash,
                    files_count=len(items),
                    is_repo=(spec.input_shape == "repo"),
                ),
                semgrep_rules_dir or DEFAULT_SEMGREP_RULES_DIR,
            )

        timeout_s = DEFAULT_TIMEOUTS.get(spec.name, 120)
        res = run_docker_scanner(
            spec=spec,
            cfg=ExecutionConfig(timeout_seconds=timeout_s),
            mounts=mounts,
            scanner_args=args,
        )
        redacted_stdout = redact_secrets(res.stdout or "")
        redacted_stderr = redact_secrets(res.stderr or "")
        raw_bytes = (redacted_stdout or redacted_stderr).encode("utf-8")
        raw_hash = hashlib.sha256(raw_bytes).hexdigest()

        raw_output_dir.mkdir(parents=True, exist_ok=True)
        raw_path = raw_output_dir / f"{raw_hash}.json"
        raw_path.write_bytes(raw_bytes)

        status, machine_out, err_reason = classify_scanner_status(
            scanner_name=spec.name,
            exit_code=res.exit_code,
            stdout=redacted_stdout,
            stderr=redacted_stderr,
            timed_out=res.timed_out,
            infra_error=res.infra_error,
        )
        findings: list[NormalisedFinding] = []
        if status in {"completed_with_findings", "completed_zero_findings"}:
            findings = normalise_scanner_output(
                scanner_name=spec.name,
                machine_output=machine_out or redacted_stdout,
                raw_ref=str(raw_path),
                mappings_dir=mappings_dir or DEFAULT_MAPPINGS_DIR,
            )
            if findings and status == "completed_zero_findings":
                status = "completed_with_findings"
            elif not findings and status == "completed_with_findings":
                status = "completed_zero_findings"

        default_wf = items[0].workflow_id if len(items) == 1 else None
        grouped = split_findings_by_workflow(findings, name_to_wf, default_workflow_id=default_wf)
        adapter_res = PartBBatchResult(
            scanner=spec.name,
            scanner_version=spec.version,
            image_digest=spec.image_digest,
            config_hash=spec.config_hash,
            status=status,
            exit_code=res.exit_code,
            runtime_ms=res.runtime_ms,
            files_analysed=len(items),
            raw_output_hash=raw_hash,
            findings=tuple(findings),
            error=None
            if status in TERMINAL_OK_STATUSES
            else (err_reason or redacted_stderr[:500] or f"exit={res.exit_code}"),
        )
        return adapter_res, grouped, raw_path
    finally:
        shutil.rmtree(ws_root, ignore_errors=True)


def enqueue_part_b_scan(
    session: Session,
    *,
    experiment_name: str,
    dataset_id: str | None = None,
    scanner_names: list[str] | None = None,
    batch_size: int = 25,
) -> dict[str, Any]:
    """Create a Part B Experiment and idempotent batch Scan Jobs."""
    q = (
        select(Workflow, Variant)
        .join(Variant, (Variant.workflow_id == Workflow.id) & (Variant.kind == "original"))
        .where(
            Workflow.part == "B",
            Workflow.valid.is_(True),
            Workflow.duplicate_of_workflow_id.is_(None),
        )
        .order_by(Workflow.id)
    )
    if dataset_id:
        q = q.where(Workflow.dataset_id == dataset_id)
    wf_rows = session.execute(q).all()

    sq = select(Scanner).order_by(Scanner.name)
    if scanner_names:
        sq = sq.where(Scanner.name.in_(scanner_names))
    scanners = session.execute(sq).scalars().all()

    manifest = {
        "name": experiment_name,
        "part": "B",
        "dataset_id": dataset_id,
        "workflow_ids": [wf.id for wf, _ in wf_rows],
        "scanner_ids": [s.id for s in scanners],
        "batch_size": batch_size,
    }
    manifest_json = json.dumps(manifest, sort_keys=True)
    manifest_hash = hashlib.sha256(manifest_json.encode("utf-8")).hexdigest()
    exp_id = session.execute(
        text(
            "SELECT public.gamut_create_benchmark_experiment(CAST(:manifest AS jsonb), :manifest_hash)"
        ),
        {"manifest": manifest_json, "manifest_hash": manifest_hash},
    ).scalar_one()
    exp = session.get(Experiment, exp_id)
    assert exp is not None

    existing_jobs = session.execute(
        select(Job.id).where(Job.experiment_id == exp.id, Job.type == "part_b_scan")
    ).scalars().all()
    if existing_jobs:
        return {
            "experiment_id": exp.id,
            "workflow_count": len(wf_rows),
            "scanner_count": len(scanners),
            "jobs_created": 0,
            "existing_jobs": len(existing_jobs),
            "manifest_hash": manifest_hash,
        }

    specs = load_scanners_lock(DEFAULT_LOCK_PATH)
    jobs_created = 0
    for sc in scanners:
        spec = specs.get(sc.name)
        eff_batch = max(1, batch_size)
        if spec and spec.input_shape == "repo":
            # §25.4: group repo-shaped scanner batches by source_repo
            by_repo: dict[str, list[tuple[Workflow, Variant]]] = {}
            for wf, var in wf_rows:
                by_repo.setdefault(wf.source_repo or "local/corpus", []).append((wf, var))
            chunks: list[list[tuple[Workflow, Variant]]] = []
            for repo_key in sorted(by_repo):
                repo_items = by_repo[repo_key]
                for idx in range(0, len(repo_items), eff_batch):
                    chunks.append(repo_items[idx : idx + eff_batch])
        else:
            chunks = [wf_rows[i : i + eff_batch] for i in range(0, len(wf_rows), eff_batch)]

        for chunk in chunks:
            payload = {
                "experiment_id": exp.id,
                "scanner_id": sc.id,
                "scanner_name": sc.name,
                "items": [
                    {
                        "workflow_id": wf.id,
                        "variant_id": var.id,
                        "input_hash": var.content_hash,
                        "storage_path": var.storage_path,
                        "expected_file": wf.path or f".github/workflows/wf_{wf.id}.yml",
                    }
                    for wf, var in chunk
                ],
            }
            session.add(
                Job(
                    experiment_id=exp.id,
                    type="part_b_scan",
                    payload=payload,
                    state="queued",
                )
            )
            jobs_created += 1

    session.flush()
    return {
        "experiment_id": exp.id,
        "workflow_count": len(wf_rows),
        "scanner_count": len(scanners),
        "jobs_created": jobs_created,
        "manifest_hash": manifest_hash,
    }


def process_part_b_job(
    session: Session,
    job: Job,
    *,
    raw_output_root: Path,
    scan_fn: Callable[
        [ScannerSpec, list[BatchItem], Path],
        tuple[PartBBatchResult, dict[int, list[NormalisedFinding]], Path],
    ]
    | None = None,
) -> dict[str, Any]:
    """Execute one Part B batch job idempotently with canonical execution & finding persistence."""
    payload = job.payload
    exp_id = int(payload["experiment_id"])
    scanner_id = int(payload["scanner_id"])
    scanner_name = str(payload["scanner_name"])
    scanner_row = session.get(Scanner, scanner_id)
    assert scanner_row is not None

    specs = load_scanners_lock(DEFAULT_LOCK_PATH)
    spec = specs[scanner_name]

    raw_items = [
        BatchItem(
            workflow_id=int(it["workflow_id"]),
            variant_id=int(it["variant_id"]),
            input_hash=str(it["input_hash"]),
            storage_path=Path(it["storage_path"]),
            expected_file=str(it["expected_file"]),
        )
        for it in payload["items"]
    ]

    # Idempotency & §8.2 cross-experiment hash cache: skip or reuse terminal executions
    pending_items: list[BatchItem] = []
    skipped_existing = 0
    reused_cached = 0
    for item in raw_items:
        existing = session.execute(
            select(Execution).where(
                Execution.experiment_id == exp_id,
                Execution.scanner_id == scanner_id,
                Execution.variant_id == item.variant_id,
                Execution.is_canonical.is_(True),
            )
        ).scalar_one_or_none()
        if existing is not None and existing.status in TERMINAL_OK_STATUSES:
            skipped_existing += 1
            continue

        cached_exec = None
        if existing is None:
            cached_exec = session.execute(
                select(Execution)
                .join(Scanner, Scanner.id == Execution.scanner_id)
                .where(
                    Execution.input_hash == item.input_hash,
                    Scanner.image_digest == scanner_row.image_digest,
                    Execution.config_hash == scanner_row.config_hash,
                    Execution.is_canonical.is_(True),
                    Execution.status.in_(TERMINAL_OK_STATUSES),
                )
                .limit(1)
            ).scalar_one_or_none()

        if cached_exec is not None:
            cache_wid = f"partb-cache-{uuid.uuid4()}"
            new_exec_id = int(
                session.execute(
                    text(
                        "SELECT public.gamut_claim_execution("
                        ":exp, :sid, :var, :ih, :ch, :wid, :lease, NULL)"
                    ),
                    {
                        "exp": exp_id,
                        "sid": scanner_id,
                        "var": item.variant_id,
                        "ih": item.input_hash,
                        "ch": scanner_row.config_hash,
                        "wid": cache_wid,
                        "lease": 60,
                    },
                ).scalar_one()
            )
            cached_findings = session.execute(
                select(Finding).where(Finding.execution_id == cached_exec.id)
            ).scalars().all()
            session.execute(
                text(
                    "SELECT public.gamut_complete_execution("
                    ":eid, :wid, :st, :ec, :rt, :fa, :rh, :brh, :er)"
                ),
                {
                    "eid": new_exec_id,
                    "wid": cache_wid,
                    "st": cached_exec.status,
                    "ec": cached_exec.exit_code,
                    "rt": cached_exec.runtime_ms or 0,
                    "fa": cached_exec.files_analysed or 1,
                    "rh": cached_exec.raw_output_hash,
                    "brh": cached_exec.batch_raw_output_hash or cached_exec.raw_output_hash,
                    "er": cached_exec.error,
                },
            )
            for cf in cached_findings:
                session.add(
                    Finding(
                        execution_id=new_exec_id,
                        scanner_id=cf.scanner_id,
                        rule_id=cf.rule_id,
                        mapped_class=cf.mapped_class,
                        file=cf.file,
                        line_start=cf.line_start,
                        line_end=cf.line_end,
                        severity=cf.severity,
                        confidence=cf.confidence,
                        message=cf.message,
                        raw=cf.raw,
                    )
                )
            reused_cached += 1
        else:
            pending_items.append(item)

    if not pending_items:
        job.state = "completed"
        session.flush()
        return {
            "job_id": job.id,
            "executed": 0,
            "skipped_existing": skipped_existing,
            "reused_cached": reused_cached,
        }

    batch_id = uuid.uuid4()
    out_dir = raw_output_root / f"exp_{exp_id}" / scanner_name
    fn = scan_fn or (lambda sp, its, d: run_scanner_on_part_b_items(sp, its, raw_output_dir=d))
    adapter_res, grouped_findings, _ = fn(spec, pending_items, out_dir)

    worker_id = f"partb-{batch_id}"
    persisted_execs = 0
    persisted_findings = 0
    for item in pending_items:
        prev_canonical = session.execute(
            select(Execution).where(
                Execution.experiment_id == exp_id,
                Execution.scanner_id == scanner_id,
                Execution.variant_id == item.variant_id,
                Execution.is_canonical.is_(True),
            )
        ).scalar_one_or_none()

        if prev_canonical is None:
            exec_id = int(
                session.execute(
                    text(
                        "SELECT public.gamut_claim_execution("
                        ":exp, :sid, :var, :ih, :ch, :wid, :lease, :bid)"
                    ),
                    {
                        "exp": exp_id,
                        "sid": scanner_id,
                        "var": item.variant_id,
                        "ih": item.input_hash,
                        "ch": scanner_row.config_hash,
                        "wid": worker_id,
                        "lease": 300,
                        "bid": str(batch_id),
                    },
                ).scalar_one()
            )
        else:
            exec_id = int(
                session.execute(
                    text(
                        "SELECT public.gamut_retry_execution(:exp, :sid, :var, :wid, :lease)"
                    ),
                    {
                        "exp": exp_id,
                        "sid": scanner_id,
                        "var": item.variant_id,
                        "wid": worker_id,
                        "lease": 300,
                    },
                ).scalar_one()
            )

        wf_findings = grouped_findings.get(item.workflow_id, [])
        if adapter_res.status in {"completed_with_findings", "completed_zero_findings"}:
            wf_status = "completed_with_findings" if wf_findings else "completed_zero_findings"
        else:
            wf_status = adapter_res.status

        session.execute(
            text(
                "SELECT public.gamut_complete_execution("
                ":ex, :wid, :st, :ec, :rt, :fa, :rh, :brh, :err)"
            ),
            {
                "ex": exec_id,
                "wid": worker_id,
                "st": wf_status,
                "ec": adapter_res.exit_code,
                "rt": adapter_res.runtime_ms,
                "fa": 1,
                "rh": adapter_res.raw_output_hash,
                "brh": adapter_res.raw_output_hash,
                "err": adapter_res.error,
            },
        )
        persisted_execs += 1

        for nf in wf_findings:
            session.add(
                Finding(
                    execution_id=exec_id,
                    scanner_id=scanner_id,
                    rule_id=nf.rule_id,
                    mapped_class=nf.mapped_class,
                    file=item.expected_file,
                    line_start=nf.line_start,
                    line_end=nf.line_end,
                    severity=nf.severity,
                    message=nf.message,
                    raw=nf.raw_json,
                )
            )
            persisted_findings += 1

    job.state = "completed" if adapter_res.status in TERMINAL_OK_STATUSES else "failed"
    session.flush()
    return {
        "job_id": job.id,
        "executed": persisted_execs,
        "findings": persisted_findings,
        "skipped_existing": skipped_existing,
        "status": adapter_res.status,
    }


def run_part_b_worker_loop(
    session_factory: Any,
    *,
    worker_id: str,
    raw_output_root: Path,
    experiment_id: int | None = None,
    max_jobs: int | None = None,
) -> list[dict[str, Any]]:
    """Claim and execute only Part B batch jobs (type='part_b_scan'), never touching Part A/Lab jobs."""
    from gamut.jobs.queue import claim_next_part_b_job

    results: list[dict[str, Any]] = []
    while max_jobs is None or len(results) < max_jobs:
        with session_factory.begin() as session:
            job = claim_next_part_b_job(
                session,
                worker_id=worker_id,
                experiment_id=experiment_id,
            )
            if job is None:
                break
            res = process_part_b_job(
                session,
                job,
                raw_output_root=raw_output_root,
            )
            job.locked_by = None
            results.append(res)
    return results
