"""Maintained list of attacker-controlled GitHub Actions contexts (§6.4, §25.3)."""

from __future__ import annotations

import re

# Attacker-controlled event contexts (matrix.* is explicitly excluded per §25.3).
ATTACKER_CONTEXTS: tuple[str, ...] = (
    "github.event.pull_request.title",
    "github.event.pull_request.body",
    "github.event.pull_request.head.ref",
    "github.event.pull_request.head.label",
    "github.event.issue.title",
    "github.event.issue.body",
    "github.event.comment.body",
    "github.event.review.body",
    "github.event.review_comment.body",
    "github.event.discussion.title",
    "github.event.discussion.body",
    "github.head_ref",
)

DISPATCH_INPUT_PREFIXES: tuple[str, ...] = (
    "github.event.inputs.",
    "inputs.",
)

# Synthetic fake-token format verified in Phase 1 (never a real credential).
SYNTHETIC_GITHUB_TOKEN = "ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456"
SYNTHETIC_TOKEN_RE = re.compile(r"\bghp_[A-Za-z0-9]{20,}\b")
SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
IMAGE_DIGEST_RE = re.compile(r"@sha256:[0-9a-f]{64}$")
EXPR_RE = re.compile(r"\$\{\{\s*(.*?)\s*\}\}")
