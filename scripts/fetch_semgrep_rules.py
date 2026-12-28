"""Retrieve and verify the pinned Semgrep GitHub Actions ruleset locally.

The 27 Semgrep rule files are governed by the Semgrep Rules License v1.0
(https://semgrep.dev/legal/rules-license) and are intentionally not bundled
in the public Git repository. This script downloads the exact pinned commit
from `scanners.lock` and verifies `manifest_sha256` before enabling Semgrep.
"""

from __future__ import annotations

import io
import shutil
import tarfile
from pathlib import Path
from urllib.request import urlopen

import yaml

from gamut.scanners.adapters import verify_semgrep_rules_manifest

REPO_ROOT = Path(__file__).resolve().parents[1]
LOCK_PATH = REPO_ROOT / "scanners.lock"


def main() -> None:
    lock = yaml.safe_load(LOCK_PATH.read_text(encoding="utf-8")) or {}
    cfg = lock.get("semgrep_vendored_rules") or {}
    repo = str(cfg["repo"]).rstrip("/")
    commit = str(cfg["commit"])
    dest_dir = REPO_ROOT / str(cfg["vendored_path"])
    expected_count = int(cfg["file_count"])

    if verify_semgrep_rules_manifest(dest_dir, LOCK_PATH):
        print(f"Semgrep rules already present and verified at {dest_dir}")
        return

    tarball_url = f"{repo}/archive/{commit}.tar.gz"
    print(f"Downloading pinned Semgrep rules from {tarball_url} ...")
    with urlopen(tarball_url, timeout=60) as resp:  # noqa: S310
        archive_bytes = resp.read()

    if dest_dir.exists():
        shutil.rmtree(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)

    prefix = f"semgrep-rules-{commit}/yaml/github-actions/"
    extracted = 0
    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:gz") as tf:
        for member in tf.getmembers():
            if not member.isfile() or not member.name.startswith(prefix):
                continue
            rel = member.name[len(prefix) :]
            if not rel or rel.startswith("/") or ".." in Path(rel).parts:
                continue
            target = dest_dir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            fobj = tf.extractfile(member)
            if fobj is not None:
                target.write_bytes(fobj.read())
                extracted += 1

    if extracted != expected_count:
        raise RuntimeError(
            f"Expected {expected_count} rule files under {prefix}, extracted {extracted}"
        )
    if not verify_semgrep_rules_manifest(dest_dir, LOCK_PATH):
        raise RuntimeError("Fetched Semgrep rules failed manifest_sha256 verification!")
    print(f"Verified {extracted} Semgrep rule files at {dest_dir} (Semgrep Rules License v1.0).")


if __name__ == "__main__":
    main()
