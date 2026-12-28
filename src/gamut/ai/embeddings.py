"""Stage D local embedding provider abstraction and dimension validation."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

import httpx

DEFAULT_OLLAMA_BASE_URL = "http://127.0.0.1:11434"
DEFAULT_EMBED_MODEL = "nomic-embed-text"
DEFAULT_EMBED_TIMEOUT_S = 15.0
MAX_EMBED_TEXT_CHARS = 8000


class EmbeddingError(RuntimeError):
    """Raised when local embedding generation fails or returns invalid vectors."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class EmbeddingConfig:
    provider: str
    model: str
    base_url: str
    timeout_s: float
    configured: bool


@dataclass(frozen=True)
class EmbeddingStatus:
    configured: bool
    available: bool
    provider: str | None
    model: str | None
    dimensions: int | None
    reason: str | None = None


@runtime_checkable
class EmbeddingProvider(Protocol):
    """Protocol for local or test-injected embedding providers."""

    @property
    def model_name(self) -> str: ...

    def embed_texts(self, texts: list[str]) -> list[list[float]]: ...


def get_embedding_config() -> EmbeddingConfig:
    """Load local embedding configuration from environment variables."""
    provider = os.environ.get("GAMUT_AI_EMBED_PROVIDER", "ollama").strip().lower()
    if provider in ("", "none", "disabled", "off"):
        return EmbeddingConfig(
            provider="none",
            model="",
            base_url=DEFAULT_OLLAMA_BASE_URL,
            timeout_s=DEFAULT_EMBED_TIMEOUT_S,
            configured=False,
        )
    model = os.environ.get("GAMUT_AI_EMBED_MODEL", DEFAULT_EMBED_MODEL).strip()
    base_url = (
        os.environ.get("GAMUT_AI_OLLAMA_URL")
        or os.environ.get("OLLAMA_HOST")
        or DEFAULT_OLLAMA_BASE_URL
    ).strip()
    if not base_url.startswith(("http://", "https://")):
        base_url = f"http://{base_url}"
    try:
        timeout_s = max(
            1.0,
            min(
                60.0,
                float(os.environ.get("GAMUT_AI_EMBED_TIMEOUT", str(DEFAULT_EMBED_TIMEOUT_S))),
            ),
        )
    except ValueError:
        timeout_s = DEFAULT_EMBED_TIMEOUT_S
    return EmbeddingConfig(
        provider=provider,
        model=model,
        base_url=base_url.rstrip("/"),
        timeout_s=timeout_s,
        configured=bool(model),
    )


def validate_embedding_vector(
    vec: list[float], *, expected_dim: int | None = None
) -> list[float]:
    """Validate that an embedding vector is non-empty, finite, and matches expected_dim."""
    if not isinstance(vec, list) or not vec:
        raise EmbeddingError("invalid_embedding", "Embedding vector must be non-empty.")
    cleaned: list[float] = []
    for x in vec:
        val = float(x)
        if not math.isfinite(val):
            raise EmbeddingError("invalid_embedding", "Embedding contains non-finite value.")
        cleaned.append(val)
    if expected_dim is not None and len(cleaned) != expected_dim:
        raise EmbeddingError(
            "embedding_dimension_mismatch",
            f"Expected embedding dimension {expected_dim}, got {len(cleaned)}.",
        )
    return cleaned


class OllamaEmbeddingProvider:
    """Local Ollama embedding provider using /api/embed (or /api/embeddings fallback)."""

    def __init__(self, cfg: EmbeddingConfig) -> None:
        self.cfg = cfg

    @property
    def model_name(self) -> str:
        return self.cfg.model

    def probe_available(self) -> EmbeddingStatus:
        """Check whether the local Ollama daemon is reachable and has the configured model."""
        if not self.cfg.configured:
            return EmbeddingStatus(
                configured=False,
                available=False,
                provider=None,
                model=None,
                dimensions=None,
                reason="Embedding provider disabled.",
            )
        try:
            with httpx.Client(timeout=min(self.cfg.timeout_s, 3.0)) as client:
                resp = client.get(f"{self.cfg.base_url}/api/tags")
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:
            return EmbeddingStatus(
                configured=True,
                available=False,
                provider=self.cfg.provider,
                model=self.cfg.model,
                dimensions=None,
                reason=f"Local Ollama unavailable: {type(exc).__name__}",
            )
        models = [
            str(m.get("name", ""))
            for m in (data.get("models") or [])
            if isinstance(m, dict)
        ]
        target = self.cfg.model
        has_model = any(
            m == target or m.startswith(f"{target}:") for m in models
        )
        if not has_model:
            return EmbeddingStatus(
                configured=True,
                available=False,
                provider=self.cfg.provider,
                model=self.cfg.model,
                dimensions=None,
                reason=f"Embedding model '{target}' is not installed in Ollama.",
            )
        return EmbeddingStatus(
            configured=True,
            available=True,
            provider=self.cfg.provider,
            model=self.cfg.model,
            dimensions=None,
            reason=None,
        )

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        bounded = [t[:MAX_EMBED_TEXT_CHARS] for t in texts]
        try:
            with httpx.Client(timeout=self.cfg.timeout_s) as client:
                resp = client.post(
                    f"{self.cfg.base_url}/api/embed",
                    json={"model": self.cfg.model, "input": bounded},
                )
                if resp.status_code == 404:
                    # Older Ollama fallback: /api/embeddings single prompt
                    out: list[list[float]] = []
                    for item in bounded:
                        single = client.post(
                            f"{self.cfg.base_url}/api/embeddings",
                            json={"model": self.cfg.model, "prompt": item},
                        )
                        single.raise_for_status()
                        vec = single.json().get("embedding")
                        out.append(validate_embedding_vector(vec))
                    return out
                resp.raise_for_status()
                payload = resp.json()
        except EmbeddingError:
            raise
        except Exception as exc:
            raise EmbeddingError(
                "embedding_provider_unavailable",
                f"Local embedding request failed: {type(exc).__name__}",
            ) from exc

        embeddings = payload.get("embeddings")
        if not isinstance(embeddings, list) or len(embeddings) != len(bounded):
            raise EmbeddingError(
                "invalid_embedding_response",
                "Embedding response length mismatch.",
            )
        expected_dim: int | None = None
        validated: list[list[float]] = []
        for vec in embeddings:
            clean = validate_embedding_vector(vec, expected_dim=expected_dim)
            expected_dim = len(clean)
            validated.append(clean)
        return validated


def get_embedding_provider() -> tuple[EmbeddingProvider | None, EmbeddingStatus]:
    """Return `(provider, status)` for the configured local embedding backend."""
    cfg = get_embedding_config()
    if not cfg.configured:
        return None, EmbeddingStatus(
            configured=False,
            available=False,
            provider=None,
            model=None,
            dimensions=None,
            reason="Embedding provider disabled.",
        )
    if cfg.provider != "ollama":
        return None, EmbeddingStatus(
            configured=True,
            available=False,
            provider=cfg.provider,
            model=cfg.model,
            dimensions=None,
            reason=f"Unsupported local embedding provider: {cfg.provider}",
        )
    provider = OllamaEmbeddingProvider(cfg)
    status = provider.probe_available()
    return (provider if status.available else None), status
