"""Part B upstream repository licence verification and commit-pinned workflow fetch (§9, §25.4)."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import subprocess
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from gamut.part_a.provenance import evaluate_repository_license

_LICENSE_CANDIDATES = ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING")


@dataclass(frozen=True)
class RepoLicenceRecord:
    """Verified (or rejected) upstream repository licence and commit metadata."""

    repo: str
    spdx_license: str | None
    eligible: bool
    reason: str
    evidence_url: str
    default_branch: str | None
    commit_sha: str | None
    license_file_ref: str | None
    verified_at: str


def _http_get_json(url: str, timeout: int = 10) -> dict[str, Any]:
    with httpx.Client(timeout=timeout, follow_redirects=False) as client:
        resp = client.get(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "GAMuT-PartB-LicenceVerifier/1.0",
            },
        )
        if resp.status_code >= 400:
            raise urllib.error.HTTPError(url, resp.status_code, resp.reason_phrase, resp.headers, None)
        return resp.json()


def _http_get_text(url: str, timeout: int = 10) -> tuple[int, str]:
    with httpx.Client(timeout=timeout, follow_redirects=False) as client:
        resp = client.get(
            url,
            headers={"User-Agent": "GAMuT-PartB-Fetcher/1.0"},
        )
        return int(resp.status_code), resp.text


def _resolve_commit_via_git(repo: str, branch: str, timeout: int = 10) -> str | None:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    res = subprocess.run(
        ["git", "ls-remote", f"https://github.com/{repo}.git", f"refs/heads/{branch}"],
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
        check=False,
    )
    if res.returncode != 0 or not res.stdout.strip():
        return None
    sha = res.stdout.strip().split()[0]
    if len(sha) == 40 and all(ch in "0123456789abcdef" for ch in sha.lower()):
        return sha.lower()
    return None


def verify_repo_licence_and_commit(
    repo: str,
    *,
    http_json_fn: Any = _http_get_json,
    http_text_fn: Any = _http_get_text,
    git_ls_remote_fn: Any = _resolve_commit_via_git,
) -> RepoLicenceRecord:
    """Verify a GitHub repository's SPDX licence, root licence file, and pinned commit SHA."""
    now = datetime.now(UTC).isoformat()
    api_url = f"https://api.github.com/repos/{repo}"
    try:
        meta = http_json_fn(api_url)
    except urllib.error.HTTPError as exc:
        reason = f"github_api_http_{exc.code}"
        if exc.code == 403:
            reason = "unverified_rate_limited"
        return RepoLicenceRecord(
            repo=repo,
            spdx_license=None,
            eligible=False,
            reason=reason,
            evidence_url=api_url,
            default_branch=None,
            commit_sha=None,
            license_file_ref=None,
            verified_at=now,
        )
    except Exception as exc:
        return RepoLicenceRecord(
            repo=repo,
            spdx_license=None,
            eligible=False,
            reason=f"github_api_error:{type(exc).__name__}",
            evidence_url=api_url,
            default_branch=None,
            commit_sha=None,
            license_file_ref=None,
            verified_at=now,
        )

    lic_obj = meta.get("license") or {}
    spdx = lic_obj.get("spdx_id") if isinstance(lic_obj, dict) else None
    decision = evaluate_repository_license(repo, spdx, evidence_url=api_url)
    default_branch = str(meta.get("default_branch") or "main")

    if not decision.eligible:
        return RepoLicenceRecord(
            repo=repo,
            spdx_license=spdx,
            eligible=False,
            reason=decision.reason,
            evidence_url=api_url,
            default_branch=default_branch,
            commit_sha=None,
            license_file_ref=None,
            verified_at=now,
        )

    commit_sha = git_ls_remote_fn(repo, default_branch)
    if not commit_sha:
        return RepoLicenceRecord(
            repo=repo,
            spdx_license=spdx,
            eligible=False,
            reason="commit_resolution_failed",
            evidence_url=api_url,
            default_branch=default_branch,
            commit_sha=None,
            license_file_ref=None,
            verified_at=now,
        )

    license_file_ref: str | None = None
    for cand in _LICENSE_CANDIDATES:
        raw_url = f"https://raw.githubusercontent.com/{repo}/{commit_sha}/{cand}"
        try:
            code, body = http_text_fn(raw_url)
            if code == 200 and body.strip():
                license_file_ref = raw_url
                break
        except Exception:
            continue

    if not license_file_ref:
        return RepoLicenceRecord(
            repo=repo,
            spdx_license=spdx,
            eligible=False,
            reason="missing_root_license_file",
            evidence_url=api_url,
            default_branch=default_branch,
            commit_sha=commit_sha,
            license_file_ref=None,
            verified_at=now,
        )

    return RepoLicenceRecord(
        repo=repo,
        spdx_license=spdx,
        eligible=True,
        reason="permissive_spdx_and_license_file_verified",
        evidence_url=api_url,
        default_branch=default_branch,
        commit_sha=commit_sha,
        license_file_ref=license_file_ref,
        verified_at=now,
    )


def verify_catalog_top_repos(
    csv_path: Path,
    *,
    max_repos: int = 40,
    out_json_path: Path | None = None,
) -> dict[str, Any]:
    """Verify licences for the top N repositories in the sparkrew catalog by workflow count."""
    with csv_path.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    counts = Counter(r["repo"].strip() for r in rows if r.get("repo"))
    ordered_repos = [repo for repo, _ in counts.most_common()]

    checked: list[RepoLicenceRecord] = []
    unverified_remaining: list[dict[str, Any]] = []

    for idx, repo in enumerate(ordered_repos):
        if idx >= max_repos:
            unverified_remaining.append(
                {
                    "repo": repo,
                    "workflow_count": counts[repo],
                    "eligible": False,
                    "reason": "unverified_api_budget_limit",
                }
            )
            continue
        rec = verify_repo_licence_and_commit(repo)
        checked.append(rec)
        if rec.reason == "unverified_rate_limited":
            # Stop hitting GitHub API once rate-limited
            for rem_repo in ordered_repos[idx + 1 :]:
                unverified_remaining.append(
                    {
                        "repo": rem_repo,
                        "workflow_count": counts[rem_repo],
                        "eligible": False,
                        "reason": "unverified_rate_limited",
                    }
                )
            break

    eligible_repos = [r for r in checked if r.eligible]
    rejected_repos = [r for r in checked if not r.eligible]

    summary = {
        "catalog_csv": str(csv_path),
        "total_catalog_workflows": len(rows),
        "total_catalog_repos": len(ordered_repos),
        "repos_checked": len(checked),
        "eligible_repos_count": len(eligible_repos),
        "rejected_repos_count": len(rejected_repos),
        "unverified_remaining_repos_count": len(unverified_remaining),
        "eligible_workflows_in_checked_repos": sum(counts[r.repo] for r in eligible_repos),
        "checked_repos": [asdict(r) for r in checked],
        "unverified_remaining": unverified_remaining,
    }
    if out_json_path is not None:
        out_json_path.parent.mkdir(parents=True, exist_ok=True)
        out_json_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def fetch_verified_workflows(
    csv_path: Path,
    licence_records: list[RepoLicenceRecord],
    dest_dir: Path,
    *,
    max_workflows: int = 120,
    http_text_fn: Any = _http_get_text,
) -> dict[str, Any]:
    """Fetch workflows only from licence-verified repos at their exact pinned commit SHA."""
    by_repo = {r.repo: r for r in licence_records if r.eligible and r.commit_sha}
    with csv_path.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    dest_dir.mkdir(parents=True, exist_ok=True)
    source_metadata_map: dict[str, dict[str, Any]] = {}
    fetched: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []

    for row in rows:
        if len(fetched) >= max_workflows:
            break
        repo = (row.get("repo") or "").strip()
        wf_path = (row.get("workflow_file") or "").strip().lstrip("/")
        if repo not in by_repo:
            continue
        if not wf_path.endswith((".yml", ".yaml")) or ".." in wf_path.split("/"):
            skipped.append({"repo": repo, "path": wf_path, "reason": "invalid_workflow_path"})
            continue

        rec = by_repo[repo]
        assert rec.commit_sha is not None
        raw_url = f"https://raw.githubusercontent.com/{repo}/{rec.commit_sha}/{wf_path}"
        try:
            code, content = http_text_fn(raw_url)
        except urllib.error.HTTPError as exc:
            skipped.append({"repo": repo, "path": wf_path, "reason": f"fetch_http_{exc.code}"})
            continue
        except Exception as exc:
            skipped.append({"repo": repo, "path": wf_path, "reason": f"fetch_error:{type(exc).__name__}"})
            continue

        if code != 200 or not content.strip():
            skipped.append({"repo": repo, "path": wf_path, "reason": f"empty_or_status_{code}"})
            continue

        rel_dest = f"{repo}/{wf_path}"
        out_path = dest_dir / rel_dest
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(content, encoding="utf-8")
        sha256 = hashlib.sha256(content.encode("utf-8")).hexdigest()

        meta = {
            "source_repo": repo,
            "path": wf_path,
            "commit_sha": rec.commit_sha,
            "licence": rec.spdx_license,
            "license_file_ref": rec.license_file_ref,
            "licence_verified_at": rec.verified_at,
            "evidence_url": rec.evidence_url,
            "source_url": raw_url,
            "original_sha256": sha256,
            "fetch_status": "fetched_ok",
        }
        source_metadata_map[rel_dest] = meta
        fetched.append(meta)

    return {
        "dest_dir": str(dest_dir),
        "fetched_count": len(fetched),
        "skipped_count": len(skipped),
        "fetched": fetched,
        "skipped": skipped,
        "source_metadata_map": source_metadata_map,
    }
