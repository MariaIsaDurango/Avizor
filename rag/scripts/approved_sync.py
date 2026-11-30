"""Fail-closed, manually authorised official RAG ingestion with recoverable backup.

Run only on the host that owns CHROMA_PATH. Never runs as part of daily discovery.
"""

import argparse
import json
from datetime import date
from pathlib import Path

from rag.scripts.corpus_maintenance import (
    MAX_ROWS,
    atomic_json,
    inventory,
    open_official_collection,
    validated_approved,
)
from rag.src.ingestion.pipeline import ingest, resolve_official_path


def export_backup(collection, destination: Path, *, revision: str) -> dict:
    """Export all official chunks before writes; never replace an existing backup."""
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Backup path exists")
    n = collection.count()
    if n > MAX_ROWS:
        raise ValueError("Collection exceeds bounded backup limit")
    rows = {"ids": [], "documents": [], "metadatas": [], "embeddings": []}
    for offset in range(0, n, 100):
        part = collection.get(
            limit=min(100, n - offset),
            offset=offset,
            include=["documents", "metadatas", "embeddings"],
        )
        for field, field_rows in rows.items():
            value = part[field]
            field_rows.extend(value.tolist() if hasattr(value, "tolist") else value)
    if any(len(value) != n for value in rows.values()) or len(set(rows["ids"])) != n:
        raise ValueError("Incomplete Chroma backup; refuse ingestion")
    atomic_json(
        destination,
        {
            "collection": "official_notices",
            "embedding_revision": revision,
            "rows": rows,
        },
        sensitive=True,
    )
    return {"backed_up_chunks": n, "backup_created": True}


def preflight(paths: list[Path], approvals: Path, *, today: date, path: Path) -> dict:
    """Validate complete batch and inspect existing collection, without writing."""
    notices = validated_approved(paths, approvals, today=today)
    collection, meta = open_official_collection(path)
    state = inventory(collection, today=today)
    if state["suspicious_ids"]:
        raise ValueError("Suspicious existing metadata: refuse ingestion")
    return {
        "notices": notices,
        "collection": collection,
        "revision": meta["embedding_revision"],
        "fingerprint": state["fingerprint"],
        "existing_chunks": state["chunks"],
        "existing_urls": state["distinct_urls"],
    }


def sync(
    paths: list[Path],
    approvals: Path,
    *,
    today: date,
    path: Path,
    apply: bool = False,
    expected_fingerprint: str | None = None,
    backup: Path | None = None,
    confirm: str = "",
    embedder_factory=None,
    chunker_factory=None,
    store_factory=None,
) -> dict:
    """Dry-run by default; only write on explicit fingerprint-confirmed approval."""
    state = preflight(paths, approvals, today=today, path=path)
    public = {
        "mode": "dry_run" if not apply else "approved_ingestion",
        "approved_documents": len(state["notices"]),
        "existing_chunks": state["existing_chunks"],
        "existing_urls": state["existing_urls"],
        "fingerprint": state["fingerprint"],
        "embedding_revision": state["revision"],
    }
    if not apply:
        return public
    if confirm != "INDEX_APPROVED_WITH_BACKUP":
        raise ValueError("Explicit approval confirmation required")
    if expected_fingerprint != state["fingerprint"]:
        raise ValueError("Stale or missing expected fingerprint: refuse ingestion")
    if backup is None:
        raise ValueError("Backup path required")
    # Lazy-load heavyweight libraries only after validation.
    if embedder_factory is None:
        from rag.src.vector_store.embeddings import E5Embedder

        embedder_factory = E5Embedder
    if chunker_factory is None:
        from rag.src.ingestion.chunker import TokenChunker

        chunker_factory = TokenChunker
    if store_factory is None:
        from rag.src.vector_store.chroma_store import ChromaStore

        store_factory = ChromaStore
    embedder = embedder_factory(state["revision"])
    if embedder.revision != state["revision"]:
        raise ValueError("Embedding revision differs from deployed collection")
    chunker = chunker_factory(embedder.tokenizer)
    # Export all rows before opening the ingestion store for writes.
    snapshot = export_backup(state["collection"], backup, revision=state["revision"])
    store = store_factory(path, revision=state["revision"], synthetic=False)
    # Re-check metadata fingerprint immediately before writes. This is not a
    # distributed lock; require single-writer maintenance window in deployment.
    if inventory(store.collection, today=today)["fingerprint"] != expected_fingerprint:
        raise ValueError("Collection changed after backup; refuse ingestion")
    result = ingest(state["notices"], chunker, embedder, store)
    return {**public, **snapshot, "ingestion": result}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, action="append", required=True)
    parser.add_argument("--approvals", type=Path, required=True)
    parser.add_argument("--path", type=Path)
    parser.add_argument(
        "--apply", action="store_true", help="Explicitly write to existing Chroma"
    )
    parser.add_argument(
        "--expected-fingerprint", help="Fingerprint from dry-run on SAME volume"
    )
    parser.add_argument(
        "--backup", type=Path, help="New private recovery file; must not exist"
    )
    parser.add_argument("--confirm", default="", help="INDEX_APPROVED_WITH_BACKUP")
    args = parser.parse_args()
    path = resolve_official_path()
    if args.path and args.path.resolve() != path:
        parser.error("Provided path differs from configured CHROMA_PATH")
    if args.apply and (not args.backup or not args.expected_fingerprint):
        parser.error("--apply requires --backup and --expected-fingerprint")
    result = sync(
        args.input,
        args.approvals,
        today=date.today(),
        path=path,
        apply=args.apply,
        expected_fingerprint=args.expected_fingerprint,
        backup=args.backup,
        confirm=args.confirm,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
