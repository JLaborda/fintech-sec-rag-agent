"""AOSS upsert indexer (derived vectors)."""

from __future__ import annotations

from typing import Any, Protocol

from sec_signals.models.filing import Chunk
from sec_signals.retrieve.embedder import Embedder


class SearchIndexerClient(Protocol):
    def index(self, *, index: str, id: str, body: dict[str, Any]) -> Any: ...
    def delete_by_query(self, *, index: str, body: dict[str, Any]) -> Any: ...


class ChunkIndexer:
    def __init__(
        self,
        *,
        embedder: Embedder,
        client: SearchIndexerClient,
        index_name: str = "sec-10k-chunks",
    ) -> None:
        self._embedder = embedder
        self._client = client
        self.index_name = index_name

    def upsert_chunks(self, chunks: list[Chunk]) -> int:
        pending_indexes = [i for i, chunk in enumerate(chunks) if chunk.embedding is None]
        pending_texts = [chunks[i].text for i in pending_indexes]
        if pending_texts:
            if hasattr(self._embedder, "embed_many"):
                vectors = self._embedder.embed_many(pending_texts)
            else:
                vectors = [self._embedder.embed(text) for text in pending_texts]
            if len(vectors) != len(pending_texts):
                raise ValueError("embedder returned a different number of vectors than chunks")
        else:
            vectors = []

        assigned = {index: vector for index, vector in zip(pending_indexes, vectors, strict=True)}
        count = 0
        for i, chunk in enumerate(chunks):
            embedding = chunk.embedding if chunk.embedding is not None else assigned[i]
            body = {
                "chunk_id": chunk.chunk_id,
                "ticker": chunk.ticker.value,
                "cik": chunk.cik,
                "accession_number": chunk.accession_number,
                "form": chunk.form.value,
                "filing_date": chunk.filing_date.isoformat(),
                "section": chunk.section,
                "item": chunk.item,
                "text": chunk.text,
                "char_start": chunk.char_start,
                "char_end": chunk.char_end,
                "embedding": embedding,
            }
            self._client.index(index=self.index_name, id=chunk.chunk_id, body=body)
            count += 1
        return count

    def delete_accession(self, accession_number: str) -> None:
        self._client.delete_by_query(
            index=self.index_name,
            body={"query": {"term": {"accession_number": accession_number}}},
        )
