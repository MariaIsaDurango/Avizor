"""Safety regression tests for corpus review, diagnostics and guarded expiry."""

import json
from datetime import date

import pytest

from rag.scripts.corpus_maintenance import (
    apply_expiry,
    expiry_plan,
    inventory,
    review_candidates,
    validated_approved,
)
from rag.src.ingestion.cleaner import content_hash

TODAY = date(2026, 11, 30)
URL = "https://www.incibe.es/ciudadania/avisos/aviso-de-prueba"


def record():
    text = "Aviso oficial de prueba para validar la integridad del corpus."
    return {
        "source": "incibe",
        "url": URL,
        "title": "Aviso de prueba",
        "published_at": "2026-10-25",
        "scraped_at": "2026-11-30T12:00:00+00:00",
        "text": text,
        "content_hash": content_hash(text),
        "reuse_reference": "Permiso verificado solo para tests",
        "synthetic": False,
    }


class FakeCollection:
    def __init__(self, rows):
        self.rows = rows

    def count(self):
        return len(self.rows)

    def get(self, *, limit=None, offset=0, include=None, ids=None):
        selected = [(k, v) for k, v in self.rows.items() if ids is None or k in ids]
        if ids is None:
            selected = (
                selected[offset : offset + limit] if limit is not None else selected
            )
        return {
            "ids": [k for k, _ in selected],
            "metadatas": [v["meta"] for _, v in selected],
            "documents": [v["text"] for _, v in selected],
            "embeddings": [v["vector"] for _, v in selected],
        }

    def delete(self, *, ids):
        for identifier in ids:
            del self.rows[identifier]


def row(published="2024-01-15", source="incibe"):
    return {
        "meta": {
            "source": source,
            "url": URL,
            "published_at": published,
            "content_hash": "sha256:xyz",
        },
        "text": "Test document",
        "vector": [1.0, 0.0],
    }


def test_review_never_auto_approves_and_leaves_out_full_text(tmp_path):
    path = tmp_path / "notices.json"
    path.write_text(json.dumps([record()]), encoding="utf-8")
    result = review_candidates([path], today=TODAY)
    assert result["auto_approvals"] == 0
    assert result["candidates"][0]["status"] == "human_review_required"
    assert "Aviso oficial" not in json.dumps(result)


def test_review_rejects_hash_mismatch(tmp_path):
    path = tmp_path / "notices.json"
    broken = record()
    broken["content_hash"] = "sha256:other"
    path.write_text(json.dumps([broken]), encoding="utf-8")
    result = review_candidates([path], today=TODAY)
    assert not result["candidates"]
    assert result["errors"][0]["reason"] == "ValueError"


def test_no_document_without_human_approval(tmp_path):
    path = tmp_path / "notices.json"
    path.write_text(json.dumps([record()]), encoding="utf-8")
    approvals = tmp_path / "approvals.json"
    approvals.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="approval"):
        validated_approved([path], approvals, today=TODAY)
    approvals.write_text(
        json.dumps(
            {
                URL: {
                    "content_hash": record()["content_hash"],
                    "rag_allowed": True,
                    "reference": "Review logged by human",
                    "threat_type": "smishing",
                }
            }
        ),
        encoding="utf-8",
    )
    assert len(validated_approved([path], approvals, today=TODAY)) == 1


def test_inventory_detects_expired_and_suspicious_records():
    collection = FakeCollection(
        {"old": row(), "new": row("2026-01-15"), "bad": row("2032-01-01")}
    )
    report = inventory(collection, today=TODAY)
    assert report["expired_ids"] == ["old"]
    assert report["suspicious_ids"] == ["bad"]


def test_expiry_requires_live_plan_and_backup(tmp_path):
    collection = FakeCollection({"old": row(), "new": row("2026-01-15")})
    plan = expiry_plan(collection, today=TODAY, model_revision="main")
    backup = tmp_path / "backup.json"
    with pytest.raises(ValueError, match="confirmation"):
        apply_expiry(
            collection, plan, today=TODAY, revision="main", backup=backup, confirm="no"
        )
    collection.rows["unexpected"] = row("2026-01-16")
    with pytest.raises(ValueError, match="Stale plan"):
        apply_expiry(
            collection,
            plan,
            today=TODAY,
            revision="main",
            backup=backup,
            confirm="REMOVE_EXPIRED_WITH_BACKUP",
        )
    assert not backup.exists()
    del collection.rows["unexpected"]
    result = apply_expiry(
        collection,
        plan,
        today=TODAY,
        revision="main",
        backup=backup,
        confirm="REMOVE_EXPIRED_WITH_BACKUP",
    )
    assert result["deleted_chunks"] == 1
    assert list(collection.rows) == ["new"]
    saved = json.loads(backup.read_text(encoding="utf-8"))
    assert saved["rows"]["ids"] == ["old"]
    assert backup.stat().st_mode & 0o777 == 0o600


def test_expiry_never_prunes_suspicious_records(tmp_path):
    collection = FakeCollection({"old": row(), "broken": row("2032-01-01")})
    plan = expiry_plan(collection, today=TODAY, model_revision="main")
    with pytest.raises(ValueError, match="suspicious"):
        apply_expiry(
            collection,
            plan,
            today=TODAY,
            revision="main",
            backup=tmp_path / "backup.json",
            confirm="REMOVE_EXPIRED_WITH_BACKUP",
        )


def test_expiry_refuses_existing_backup(tmp_path):
    collection = FakeCollection({"old": row()})
    plan = expiry_plan(collection, today=TODAY, model_revision="main")
    backup = tmp_path / "backup.json"
    backup.write_text("existing", encoding="utf-8")
    with pytest.raises(FileExistsError):
        apply_expiry(
            collection,
            plan,
            today=TODAY,
            revision="main",
            backup=backup,
            confirm="REMOVE_EXPIRED_WITH_BACKUP",
        )
