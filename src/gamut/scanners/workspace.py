"""Ephemeral, deterministic input-workspace preparation for file and repo scanners."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from gamut.mutate.bundle import normalize_bundle_path


@dataclass
class PreparedWorkspace:
    """Ephemeral workspace holding read-only workflow/repo inputs for one scanner run."""

    root: Path
    primary_rel_path: str
    primary_host_path: Path
    input_hash: str
    files_count: int
    is_repo: bool

    def cleanup(self) -> None:
        """Remove the ephemeral workspace directory safely."""
        shutil.rmtree(self.root, ignore_errors=True)


def _deterministic_git_init(repo_dir: Path) -> None:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "gamut",
        "GIT_AUTHOR_EMAIL": "gamut@localhost",
        "GIT_COMMITTER_NAME": "gamut",
        "GIT_COMMITTER_EMAIL": "gamut@localhost",
        "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z",
        "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z",
    }
    for cmd in (
        ["git", "init", "-b", "main"],
        ["git", "add", "-A"],
        ["git", "commit", "-m", "gamut-snapshot", "--no-gpg-sign"],
    ):
        subprocess.run(
            cmd,
            cwd=repo_dir,
            env=env,
            check=True,
            capture_output=True,
            text=True,
            timeout=15,
        )


def _make_world_readable(root: Path) -> None:
    """Ensure ephemeral read-only workspace is readable by non-root Docker container users."""
    os.chmod(root, 0o755)
    for item in root.rglob("*"):
        os.chmod(item, 0o755 if item.is_dir() else 0o644)


def prepare_workspace(
    *,
    workflow_yaml: str,
    input_shape: str,
    primary_rel_path: str = ".github/workflows/ci.yml",
    bundle_files: dict[str, bytes] | None = None,
    base_tmp_dir: Path | None = None,
) -> PreparedWorkspace:
    """Create an isolated temporary directory shaped for either 'file' or 'repo' scanners."""
    root = Path(tempfile.mkdtemp(prefix="gamut_run_", dir=base_tmp_dir))
    os.chmod(root, 0o755)
    try:
        norm_primary = normalize_bundle_path(primary_rel_path)
        if not norm_primary.startswith(".github/workflows/"):
            norm_primary = f".github/workflows/{Path(norm_primary).name}"

        if input_shape == "repo":
            target_file = root / norm_primary
            target_file.parent.mkdir(parents=True, exist_ok=True)
            target_file.write_text(workflow_yaml, encoding="utf-8")
            files_count = 1
            for rel, content in sorted((bundle_files or {}).items()):
                norm_rel = normalize_bundle_path(rel)
                if norm_rel == norm_primary:
                    continue
                dest = root / norm_rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(content)
                files_count += 1
            _deterministic_git_init(root)
            is_repo = True
            rel_out = norm_primary
        else:
            target_file = root / norm_primary
            target_file.parent.mkdir(parents=True, exist_ok=True)
            target_file.write_text(workflow_yaml, encoding="utf-8")
            files_count = 1
            is_repo = False
            rel_out = norm_primary

        _make_world_readable(root)
        input_hash = hashlib.sha256(workflow_yaml.encode("utf-8")).hexdigest()
        return PreparedWorkspace(
            root=root,
            primary_rel_path=rel_out,
            primary_host_path=target_file,
            input_hash=input_hash,
            files_count=files_count,
            is_repo=is_repo,
        )
    except Exception:
        shutil.rmtree(root, ignore_errors=True)
        raise
