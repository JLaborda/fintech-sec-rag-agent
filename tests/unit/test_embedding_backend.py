"""Embedding backend selection, batching, and dimensions (no live AWS or model download)."""

from __future__ import annotations

import json
from datetime import date
from io import BytesIO
from typing import Any

import pytest

from sec_signals.config import Settings
from sec_signals.models.enums import FormType
from sec_signals.models.filing import Chunk
from sec_signals.retrieve.indexer import ChunkIndexer
from sec_signals.retrieve.titan_embed import TitanEmbedClient


class _FakeFastEmbedModel:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def embed(self, documents: Any, batch_size: int = 256, **kwargs: Any):  # noqa: ANN003
        texts = [documents] if isinstance(documents, str) else list(documents)
        self.calls.append(texts)
        for _text in texts:
            yield [0.01] * 384


class _FakeTitan:
    def __init__(self) -> None:
        self.invokes = 0

    def invoke_model(self, **kwargs: Any) -> dict[str, BytesIO]:
        self.invokes += 1
        assert kwargs["modelId"] == "amazon.titan-embed-text-v2:0"
        body = json.dumps({"embedding": [0.0] * 1024}).encode("utf-8")
        return {"body": BytesIO(body)}


class _RecordingEmbedder:
    def __init__(self, dimensions: int) -> None:
        self.dimensions = dimensions
        self.batches: list[list[str]] = []

    def embed(self, text: str) -> list[float]:
        return self.embed_many([text])[0]

    def embed_many(self, texts: list[str]) -> list[list[float]]:
        self.batches.append(list(texts))
        return [[0.1] * self.dimensions for _ in texts]


class _MemIndex:
    def __init__(self) -> None:
        self.docs: list[dict[str, Any]] = []

    def index(self, *, index: str, id: str, body: dict[str, Any]) -> dict[str, str]:
        self.docs.append(body)
        return {"result": "created"}

    def delete_by_query(self, *, index: str, body: dict[str, Any]) -> dict[str, int]:
        return {"deleted": 0}


def _chunk(text: str, chunk_id: str) -> Chunk:
    return Chunk(
        chunk_id=chunk_id,
        ticker="V",
        cik="0001403161",
        accession_number="0001403161-26-000134",
        form=FormType.TEN_K,
        filing_date=date(2026, 9, 30),
        section="Risk Factors",
        item="Item 1A",
        text=text,
    )


def test_default_embeddings_backend_is_local(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SEC_SIGNALS_EMBEDDINGS", raising=False)
    monkeypatch.delenv("SEC_SIGNALS_EMBED_DIM", raising=False)
    settings = Settings.from_env()
    assert settings.embeddings_backend == "local"
    assert settings.embed_dimensions == 384


def test_titan_backend_keeps_1024_dimensions(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SEC_SIGNALS_EMBEDDINGS", "titan")
    monkeypatch.delenv("SEC_SIGNALS_EMBED_DIM", raising=False)
    settings = Settings.from_env()
    assert settings.embeddings_backend == "titan"
    assert settings.embed_dimensions == 1024


def test_unknown_embeddings_backend_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    from sec_signals.retrieve.embedder import build_embedder

    monkeypatch.setenv("SEC_SIGNALS_EMBEDDINGS", "openai")
    settings = Settings.from_env()
    with pytest.raises(ValueError, match="SEC_SIGNALS_EMBEDDINGS"):
        build_embedder(settings)


def test_build_embedder_selects_local_and_titan() -> None:
    from sec_signals.retrieve.embedder import LocalEmbedClient, build_embedder

    local = build_embedder(
        Settings(embeddings_backend="local", embed_dimensions=384),
        local_model=_FakeFastEmbedModel(),
    )
    titan = build_embedder(
        Settings(embeddings_backend="titan", embed_dimensions=1024),
        bedrock_client=_FakeTitan(),
    )
    assert isinstance(local, LocalEmbedClient)
    assert local.dimensions == 384
    assert isinstance(titan, TitanEmbedClient)
    assert titan.dimensions == 1024


def test_local_embedder_batches_and_returns_384() -> None:
    from sec_signals.retrieve.embedder import LocalEmbedClient

    model = _FakeFastEmbedModel()
    client = LocalEmbedClient(model=model, batch_size=2)
    vectors = client.embed_many(["alpha", "beta", "gamma"])
    assert len(vectors) == 3
    assert all(len(vector) == 384 for vector in vectors)
    assert model.calls == [["alpha", "beta", "gamma"]]
    assert len(client.embed("solo")) == 384


def test_titan_embed_many_still_works_with_fake_client() -> None:
    fake = _FakeTitan()
    client = TitanEmbedClient(client=fake)
    vectors = client.embed_many(["one", "two"])
    assert fake.invokes == 2
    assert [len(vector) for vector in vectors] == [1024, 1024]


def test_indexer_embeds_missing_vectors_in_one_batch() -> None:
    embedder = _RecordingEmbedder(dimensions=384)
    store = _MemIndex()
    indexer = ChunkIndexer(embedder=embedder, client=store)
    count = indexer.upsert_chunks(
        [_chunk("first chunk text", "c1"), _chunk("second chunk text", "c2")]
    )
    assert count == 2
    assert embedder.batches == [["first chunk text", "second chunk text"]]
    assert all(len(doc["embedding"]) == 384 for doc in store.docs)


def test_fastembed_is_optional_and_local_client_import_is_lazy() -> None:
    import tomllib
    from pathlib import Path

    from sec_signals.retrieve.embedder import LocalEmbedClient

    pyproject = tomllib.loads(
        (Path(__file__).resolve().parents[2] / "pyproject.toml").read_text(encoding="utf-8")
    )
    deps = pyproject["project"]["dependencies"]
    extras = pyproject["project"]["optional-dependencies"]
    assert not any(item.startswith("fastembed") for item in deps)
    assert any(item.startswith("fastembed") for item in extras["local-embed"])
    client = LocalEmbedClient(local_files_only=True)
    assert client._model is None


def test_chunk_accepts_local_384_d_embedding() -> None:
    chunk = Chunk(
        chunk_id="c1",
        ticker="V",
        cik="0001403161",
        accession_number="0001403161-26-000134",
        form=FormType.TEN_K,
        filing_date=date(2026, 9, 30),
        section="Risk Factors",
        item="Item 1A",
        text="Revenue grew.",
        embedding=[0.2] * 384,
    )
    assert chunk.embedding is not None
    assert len(chunk.embedding) == 384
