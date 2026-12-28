"""Regression tests for Docker scanner image identity verification and portable worker paths."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "scripts"))

from setup_lib.scanners import compute_build_input_hash as setup_build_hash  # noqa: E402
from setup_lib.scanners import load_lock_dict  # noqa: E402

from gamut.config import resolve_storage_path  # noqa: E402
from gamut.scanners.docker_runner import (  # noqa: E402
    run_docker_scanner,
    verify_image_digest,
    verify_image_identity,
)
from gamut.scanners.models import ExecutionConfig, ScannerSpec  # noqa: E402
from gamut.scanners.registry import load_scanners_lock  # noqa: E402


def _make_spec(**overrides: str | None) -> ScannerSpec:
    defaults: dict[str, object] = {
        "name": "zizmor",
        "version": "1.33.1",
        "tier": "general_purpose",
        "image": "gamut-zizmor:phase1",
        "image_digest": "sha256:80e8c4ec238c86cbeaa54e0816b9120ed0b61f52f1c8a75f9234c76e6bb343d3",
        "input_shape": "file",
        "default_invocation": "zizmor --offline --persona=regular --format json <file>",
        "config_hash": "ac32cd9ad078a87871d40f5194b7c2ca6a886229c1c34b19f6b2e48b2be814d1",
        "adapter_version": "1.0.0",
        "build_input_hash": "deadbeef" * 8,
    }
    defaults.update(overrides)
    return ScannerSpec(**defaults)  # type: ignore[arg-type]


def test_verify_image_identity_accepts_exact_digest_and_local_build_hash(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected_id = "sha256:80e8c4ec238c86cbeaa54e0816b9120ed0b61f52f1c8a75f9234c76e6bb343d3"
    expected_build = "abc123" * 10 + "abcd"

    # 1. Exact Docker Id match (original computer prebuilt image, no labels)
    monkeypatch.setattr(
        "gamut.scanners.docker_runner.subprocess.run",
        lambda *a, **kw: MagicMock(returncode=0, stdout=json.dumps({"Id": expected_id, "Config": {"Labels": {}}}), stderr=""),
    )
    ok, detail = verify_image_identity("gamut-zizmor:phase1", expected_id, expected_build_input_hash=expected_build)
    assert ok is True
    assert detail == "exact_lock_digest"
    assert verify_image_digest("gamut-zizmor:phase1", expected_id) is True

    # 2. Fresh-clone local build with different Docker Id but matching build_input_hash & version
    monkeypatch.setattr(
        "gamut.scanners.docker_runner.subprocess.run",
        lambda *a, **kw: MagicMock(
            returncode=0,
            stdout=json.dumps({
                "Id": "sha256:" + "1" * 64,
                "Config": {"Labels": {"org.gamut.build_input_hash": expected_build, "org.gamut.scanner_version": "1.33.1"}},
            }),
            stderr="",
        ),
    )
    ok, detail = verify_image_identity(
        "gamut-zizmor:phase1",
        expected_id,
        expected_build_input_hash=expected_build,
        expected_version="1.33.1",
    )
    assert ok is True
    assert detail == "local_build_verified"


def test_verify_image_identity_rejects_missing_mismatch_and_docker_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected_id = "sha256:80e8c4ec238c86cbeaa54e0816b9120ed0b61f52f1c8a75f9234c76e6bb343d3"
    expected_build = "abc123" * 10 + "abcd"

    # 1. Missing image
    monkeypatch.setattr(
        "gamut.scanners.docker_runner.subprocess.run",
        lambda *a, **kw: MagicMock(returncode=1, stdout="", stderr="Error: No such image: gamut-zizmor:phase1"),
    )
    ok, detail = verify_image_identity("gamut-zizmor:phase1", expected_id, expected_build_input_hash=expected_build)
    assert ok is False
    assert detail.startswith("image_missing:")

    # 2. Docker daemon unavailable
    monkeypatch.setattr(
        "gamut.scanners.docker_runner.subprocess.run",
        lambda *a, **kw: MagicMock(returncode=1, stdout="", stderr="Cannot connect to the Docker daemon"),
    )
    ok, detail = verify_image_identity("gamut-zizmor:phase1", expected_id, expected_build_input_hash=expected_build)
    assert ok is False
    assert detail.startswith("docker_unavailable:")

    # 3. Tag exists with wrong Id and wrong/missing build_input_hash (mutable tag spoof rejected)
    monkeypatch.setattr(
        "gamut.scanners.docker_runner.subprocess.run",
        lambda *a, **kw: MagicMock(
            returncode=0,
            stdout=json.dumps({
                "Id": "sha256:" + "9" * 64,
                "Config": {"Labels": {"org.gamut.build_input_hash": "0" * 64, "org.gamut.scanner_version": "1.33.1"}},
            }),
            stderr="",
        ),
    )
    ok, detail = verify_image_identity(
        "gamut-zizmor:phase1",
        expected_id,
        expected_build_input_hash=expected_build,
        expected_version="1.33.1",
    )
    assert ok is False
    assert detail.startswith("image_digest_mismatch:")

    # 4. Tag exists with matching build_input_hash but mismatched scanner_version label (rejected)
    monkeypatch.setattr(
        "gamut.scanners.docker_runner.subprocess.run",
        lambda *a, **kw: MagicMock(
            returncode=0,
            stdout=json.dumps({
                "Id": "sha256:" + "9" * 64,
                "Config": {"Labels": {"org.gamut.build_input_hash": expected_build, "org.gamut.scanner_version": "0.0.0"}},
            }),
            stderr="",
        ),
    )
    spec = _make_spec(build_input_hash=expected_build)
    out = run_docker_scanner(spec=spec, cfg=ExecutionConfig(), mounts=(), scanner_args=(), verify_digest=True)
    assert out.infra_error is not None
    assert out.infra_error.startswith("image_digest_mismatch:")


def test_lockfile_and_setup_build_input_hashes_match_and_storage_path_resolves() -> None:
    specs = load_scanners_lock()
    lock_dict = load_lock_dict(_REPO_ROOT / "scanners.lock")["scanners"]
    assert len(specs) == 8
    for name, spec in specs.items():
        assert spec.build_input_hash == setup_build_hash(_REPO_ROOT, name, lock_dict[name])

    resolved = resolve_storage_path("/home/gjaya/gamut/data/cases/README.md")
    assert resolved.is_file()
