"""Guardrails for approved-only ingestion and mandatory recovery snapshots."""

from datetime import date
from types import SimpleNamespace

import pytest

from rag.scripts import approved_sync

TODAY = date(2026, 11, 30)


class Collection:
    def __init__(self):
        self.rows = {
            "a": {"meta": {"source": "incibe"}, "text": "original", "vector": [1.0]}
        }

    def count(self):
        return len(self.rows)

    def get(self, *, limit=None, offset=0, include=None):
        values = (
            list(self.rows.items())[offset : offset + limit]
            if limit is not None
            else list(self.rows.items())
        )
        return {
            "ids": [k for k, _ in values],
            "documents": [v["text"] for _, v in values],
            "metadatas": [v["meta"] for _, v in values],
            "embeddings": [v["vector"] for _, v in values],
        }


def state(monkeypatch):
    collection = Collection()
    monkeypatch.setattr(
        approved_sync,
        "preflight",
        lambda *a, **k: {
            "notices": [object()],
            "collection": collection,
            "revision": "known",
            "fingerprint": "abc",
            "existing_chunks": 1,
            "existing_urls": 1,
        },
    )
    return collection


def test_dry_run_never_loads_encoder_or_writes(tmp_path, monkeypatch):
    state(monkeypatch)
    result = approved_sync.sync([], tmp_path / "approvals", today=TODAY, path=tmp_path)
    assert result["mode"] == "dry_run"
    assert result["approved_documents"] == 1
    assert list(tmp_path.iterdir()) == []


def test_refuses_missing_confirmation_or_stale_fingerprint(tmp_path, monkeypatch):
    state(monkeypatch)
    with pytest.raises(ValueError, match="confirmation"):
        approved_sync.sync(
            [],
            tmp_path / "a",
            today=TODAY,
            path=tmp_path,
            apply=True,
            expected_fingerprint="abc",
            backup=tmp_path / "b",
        )
    with pytest.raises(ValueError, match="fingerprint"):
        approved_sync.sync(
            [],
            tmp_path / "a",
            today=TODAY,
            path=tmp_path,
            apply=True,
            expected_fingerprint="other",
            backup=tmp_path / "b",
            confirm="INDEX_APPROVED_WITH_BACKUP",
        )
    assert not (tmp_path / "b").exists()


def test_backup_is_private_and_never_overwritten(tmp_path):
    collection = Collection()
    target = tmp_path / "backup.json"
    assert (
        approved_sync.export_backup(collection, target, revision="known")[
            "backed_up_chunks"
        ]
        == 1
    )
    assert target.stat().st_mode & 0o777 == 0o600
    with pytest.raises(FileExistsError):
        approved_sync.export_backup(collection, target, revision="known")


def test_revision_mismatch_refuses_before_backup(tmp_path, monkeypatch):
    state(monkeypatch)
    with pytest.raises(ValueError, match="revision"):
        approved_sync.sync(
            [],
            tmp_path / "a",
            today=TODAY,
            path=tmp_path,
            apply=True,
            expected_fingerprint="abc",
            backup=tmp_path / "b",
            confirm="INDEX_APPROVED_WITH_BACKUP",
            embedder_factory=lambda rev: SimpleNamespace(revision="wrong"),
        )
    assert not (tmp_path / "b").exists()


def test_approved_ingestion_requires_backup_and_stable_fingerprint(
    tmp_path, monkeypatch
):
    coll = state(monkeypatch)
    observed = []

    def fake_store(path, *, revision, synthetic):
        assert revision == "known" and synthetic is False
        return SimpleNamespace(collection=coll)

    monkeypatch.setattr(
        approved_sync, "inventory", lambda *a, **k: {"fingerprint": "abc"}
    )
    monkeypatch.setattr(
        approved_sync,
        "ingest",
        lambda notices, chunker, embedder, store: (
            observed.append("ingest") or {"unchanged": 1}
        ),
    )
    result = approved_sync.sync(
        [],
        tmp_path / "approvals",
        today=TODAY,
        path=tmp_path,
        apply=True,
        expected_fingerprint="abc",
        backup=tmp_path / "backup.json",
        confirm="INDEX_APPROVED_WITH_BACKUP",
        embedder_factory=lambda rev: SimpleNamespace(revision=rev, tokenizer=object()),
        chunker_factory=lambda tok: object(),
        store_factory=fake_store,
    )
    assert (tmp_path / "backup.json").exists()
    assert observed == ["ingest"]
    assert result["ingestion"]["unchanged"] == 1
