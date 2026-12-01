"""No-network regressions for incremental official/synthetic indexing."""

from rag.src.ingestion.pipeline import ingest
from rag.tests.test_issue41_ingestion import (
    FakeEmbedder,
    TokenChunker,
    WordTokenizer,
    long_text,
    memory_store,
    notice,
)


class CountingEmbedder(FakeEmbedder):
    def __init__(self):
        self.calls = 0

    def encode(self, texts, **kwargs):
        self.calls += 1
        return super().encode(texts, **kwargs)


def test_unchanged_snapshot_never_reembeds():
    store = memory_store()
    model = CountingEmbedder()
    chunks = TokenChunker(WordTokenizer())
    item = notice(long_text(1200))
    assert ingest([item], chunks, model, store)["inserted"] == 1
    assert model.calls == 1
    report = ingest([item], chunks, model, store)
    assert report["unchanged"] == 1
    assert report["chunks_written"] == 0
    assert model.calls == 1


def test_missing_chunk_forces_repair():
    store = memory_store()
    model = CountingEmbedder()
    chunks = TokenChunker(WordTokenizer())
    item = notice(long_text(1200))
    ingest([item], chunks, model, store)
    store.collection.rows.pop(item.chunk_id(1))
    report = ingest([item], chunks, model, store)
    assert report["updated"] == 1
    assert report["stored_chunks"] == 3
    assert model.calls == 2


def test_metadata_change_forces_rewrite():
    store = memory_store()
    model = CountingEmbedder()
    chunks = TokenChunker(WordTokenizer())
    item = notice(long_text(1200))
    ingest([item], chunks, model, store)
    store.collection.rows[item.chunk_id(0)]["metadata"]["title"] = "corrupt"
    report = ingest([item], chunks, model, store)
    assert report["updated"] == 1
    assert model.calls == 2
