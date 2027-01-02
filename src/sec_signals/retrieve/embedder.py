"""Embedding backend factory: local BGE (default) or Bedrock Titan."""

from __future__ import annotations

import os
from typing import Any, Protocol

from sec_signals.config import (
    LOCAL_EMBED_DIM,
    LOCAL_EMBED_MODEL_ID,
    Settings,
    dimensions_for_backend,
)
from sec_signals.retrieve.titan_embed import TitanEmbedClient

DEFAULT_FASTEMBED_CACHE = "/opt/fastembed"


class Embedder(Protocol):
    dimensions: int

    def embed(self, text: str) -> list[float]: ...

    def embed_many(self, texts: list[str]) -> list[list[float]]: ...


def _env_flag(name: str) -> bool:
    return os.getenv(name, "").strip().upper() in {"1", "TRUE", "YES", "ON"}


def _as_vector(raw: Any, dimensions: int) -> list[float]:
    vector = [float(value) for value in list(raw)]
    if len(vector) != dimensions:
        raise ValueError(f"expected {dimensions}-d embedding")
    return vector


class LocalEmbedClient:
    """CPU ONNX embeddings via fastembed. Model files must already be on disk in the worker."""

    def __init__(
        self,
        *,
        model: Any | None = None,
        model_name: str = LOCAL_EMBED_MODEL_ID,
        dimensions: int = LOCAL_EMBED_DIM,
        batch_size: int = 32,
        cache_dir: str | None = None,
        local_files_only: bool | None = None,
    ) -> None:
        if model_name != LOCAL_EMBED_MODEL_ID:
            raise ValueError(f"local embeddings must use {LOCAL_EMBED_MODEL_ID}")
        if dimensions != LOCAL_EMBED_DIM:
            raise ValueError("local embeddings must be 384-d")
        self.model_name = model_name
        self.dimensions = dimensions
        self.batch_size = batch_size
        self.cache_dir = cache_dir or os.getenv("FASTEMBED_CACHE_PATH", DEFAULT_FASTEMBED_CACHE)
        if local_files_only is None:
            local_files_only = _env_flag("HF_HUB_OFFLINE") or _env_flag(
                "SEC_SIGNALS_EMBED_LOCAL_FILES_ONLY"
            )
        self.local_files_only = local_files_only
        self._model = model

    def _load_model(self) -> Any:
        if self._model is None:
            try:
                from fastembed import TextEmbedding
            except ImportError as exc:
                raise ImportError(
                    "local embeddings require the optional extra: pip install '.[local-embed]'"
                ) from exc

            self._model = TextEmbedding(
                model_name=self.model_name,
                cache_dir=self.cache_dir,
                threads=1,
                local_files_only=self.local_files_only,
            )
        return self._model

    def embed(self, text: str) -> list[float]:
        return self.embed_many([text])[0]

    def embed_many(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        model = self._load_model()
        vectors = [
            _as_vector(item, self.dimensions)
            for item in model.embed(texts, batch_size=self.batch_size)
        ]
        if len(vectors) != len(texts):
            raise ValueError("local embedder returned a different number of vectors than inputs")
        return vectors


def build_embedder(
    settings: Settings,
    *,
    bedrock_client: Any | None = None,
    local_model: Any | None = None,
) -> LocalEmbedClient | TitanEmbedClient:
    backend = settings.embeddings_backend
    expected = dimensions_for_backend(backend)
    if settings.embed_dimensions != expected:
        raise ValueError(
            f"{backend} embeddings require {expected}-d vectors, got {settings.embed_dimensions}"
        )
    if backend == "local":
        return LocalEmbedClient(
            model=local_model,
            dimensions=settings.embed_dimensions,
            batch_size=settings.embed_batch_size,
        )
    if backend == "titan":
        return TitanEmbedClient(
            region=settings.aws_region,
            model_id=settings.embed_model_id,
            dimensions=settings.embed_dimensions,
            client=bedrock_client,
        )
    raise ValueError("SEC_SIGNALS_EMBEDDINGS must be 'local' or 'titan'")
