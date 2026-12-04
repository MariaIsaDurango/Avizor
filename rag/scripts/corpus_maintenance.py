"""Guarded maintenance for Avizor's local, official ChromaDB collection.

No network service, automatic content approval, or implicit production writes.
"""

import argparse
import hashlib
import json
import os
import tempfile
from collections import Counter
from datetime import date, datetime
from pathlib import Path

from rag.src.ingestion.cleaner import content_hash
from rag.src.ingestion.models import SOURCES, Notice, cutoff, official_url
from rag.src.ingestion.pipeline import load_notices, resolve_official_path
from rag.src.vector_store.chroma_store import COLLECTION

MAX_ROWS = 10000  # Fail safely rather than partial inventory/deletion.


def atomic_json(path: Path, payload: object, *, sensitive: bool = False) -> None:
    """Write a complete artifact before publishing it; sensitive backups mode 0600."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".avizor-", suffix=".tmp", dir=path.parent)
    try:
        if sensitive:
            os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def review_candidates(paths: list[Path], *, today: date) -> dict:
    """Build a metadata-only review queue; never grant permission automatically."""
    candidates = {}
    errors = []
    for path in paths:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise TypeError("Expected JSON list of full-text notices")
        for index, record in enumerate(raw):
            try:
                if not isinstance(record, dict):
                    raise TypeError("Invalid record")
                source, url = record["source"], record["url"]
                if source not in SOURCES or not official_url(source, url):
                    raise ValueError("Non-canonical official article URL")
                body = record.get("text")
                if not isinstance(body, str) or not body.strip():
                    raise ValueError("Missing full article text")
                digest = content_hash(body)
                if record.get("content_hash") not in {
                    digest,
                    digest.removeprefix("sha256:"),
                }:
                    raise ValueError("Content hash mismatch")
                published = date.fromisoformat(record["published_at"])
                if not cutoff(today) <= published <= today:
                    raise ValueError("Publication outside allowed window")
                scraped = datetime.fromisoformat(record["scraped_at"])
                if scraped.tzinfo is None or scraped.date() < published:
                    raise ValueError("Invalid scraping timestamp")
                if not record.get("reuse_reference"):
                    raise ValueError("Missing reuse permission reference")
                item = {
                    "source": source,
                    "url": url,
                    "content_hash": digest,
                    "published_at": published.isoformat(),
                    "status": "human_review_required",
                    "reuse_reference_present": True,
                }
                previous = candidates.get(url)
                if previous and previous["content_hash"] != digest:
                    raise ValueError("Conflicting versions of one URL")
                candidates[url] = item
            except (KeyError, ValueError, TypeError) as exc:
                # Avoid printing article body or URL in errors.
                errors.append(
                    {
                        "input": path.name,
                        "record_index": index,
                        "reason": type(exc).__name__,
                    }
                )
    return {
        "mode": "review_only",
        "auto_approvals": 0,
        "candidates": sorted(candidates.values(), key=lambda row: row["url"]),
        "errors": errors,
    }


def validated_approved(
    paths: list[Path], approvals: Path, *, today: date
) -> list[Notice]:
    """Fail closed if ANY submitted record lacks an exact-hash human approval."""
    manifest = json.loads(approvals.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise TypeError("Approvals must map official URLs to signed-off records")
    return load_notices(paths, synthetic=False, approvals=manifest, today=today)


def open_official_collection(path: Path):
    """Open existing collection without accidentally creating an empty database."""
    if not path.is_dir() or not (path / "chroma.sqlite3").is_file():
        raise FileNotFoundError("Chroma persistence not present at configured path")
    import chromadb

    client = chromadb.PersistentClient(path=str(path))
    names = {x if isinstance(x, str) else x.name for x in client.list_collections()}
    if COLLECTION not in names:
        raise ValueError("Official Chroma collection does not exist")
    collection = client.get_collection(COLLECTION, embedding_function=None)
    meta = collection.metadata or {}
    if (
        meta.get("corpus_mode") != "official"
        or meta.get("embedding_model") != "multilingual-e5-base"
        or meta.get("hnsw:space") != "cosine"
        or not meta.get("embedding_revision")
    ):
        raise ValueError(
            "Collection model/metadata is not compatible with official RAG"
        )
    return collection, meta


def inventory(collection, *, today: date) -> dict:
    """Inventory all IDs/metadata in bounded batches (no document bodies in report)."""
    count = collection.count()
    if count > MAX_ROWS:
        raise ValueError(
            "Collection exceeds safe inspection limit; use a larger audited tool"
        )
    seen = {}
    for offset in range(0, count, 250):
        part = collection.get(
            limit=min(250, count - offset), offset=offset, include=["metadatas"]
        )
        for identifier, meta in zip(part["ids"], part["metadatas"], strict=True):
            if identifier in seen or not isinstance(meta, dict):
                raise ValueError("Duplicate ID or invalid collection metadata")
            seen[identifier] = meta
    if len(seen) != count:
        raise ValueError("Incomplete Chroma inventory; refuse pruning")
    sources, urls, expired, suspicious = Counter(), set(), [], []
    threshold = cutoff(today)
    for identifier, meta in sorted(seen.items()):
        source, url, stamp = (
            meta.get("source"),
            meta.get("url"),
            meta.get("published_at"),
        )
        if (
            source not in SOURCES
            or not isinstance(url, str)
            or not official_url(source, url)
        ):
            suspicious.append(identifier)
            continue
        try:
            published = date.fromisoformat(stamp)
        except (ValueError, TypeError):
            suspicious.append(identifier)
            continue
        if published > today:
            suspicious.append(identifier)
            continue
        sources[source] += 1
        urls.add(url)
        if published < threshold:
            expired.append(identifier)
    # Fingerprint includes all metadata, not just IDs, to detect mid-process changes.
    normalized = json.dumps(
        seen, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )
    fingerprint = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    return {
        "as_of": today.isoformat(),
        "chunks": count,
        "distinct_urls": len(urls),
        "chunks_per_source": dict(sorted(sources.items())),
        "expired_ids": expired,
        "suspicious_ids": suspicious,
        "fingerprint": fingerprint,
    }


def expiry_plan(collection, *, today: date, model_revision: str) -> dict:
    report = inventory(collection, today=today)
    report["embedding_revision"] = model_revision
    report["operation"] = "propose_expiry_only"
    report["proposed_count"] = len(report["expired_ids"])
    report["allowed_to_delete"] = not report["suspicious_ids"]
    return report


def apply_expiry(
    collection,
    plan: dict,
    *,
    today: date,
    revision: str,
    backup: Path,
    confirm: str,
    max_delete: int = 200,
) -> dict:
    """Back up complete expired rows *before* guarded removal; reject stale plans."""
    if confirm != "REMOVE_EXPIRED_WITH_BACKUP":
        raise ValueError("Explicit deletion confirmation missing")
    if backup.exists() or backup.is_symlink():
        raise FileExistsError("Refusing to overwrite an existing backup")
    if (
        plan.get("as_of") != today.isoformat()
        or plan.get("embedding_revision") != revision
    ):
        raise ValueError("Plan date or embedding revision changed")
    current = expiry_plan(collection, today=today, model_revision=revision)
    if (
        not current["allowed_to_delete"]
        or current["fingerprint"] != plan.get("fingerprint")
        or current["expired_ids"] != plan.get("expired_ids")
    ):
        raise ValueError("Stale plan or suspicious metadata: refuse deletion")
    if plan.get("operation") != "propose_expiry_only":
        raise ValueError("Not an expiry proposal")
    ids = current["expired_ids"]
    if len(ids) > max_delete:
        raise ValueError("Too many expired chunks for a single deletion batch")
    if ids:
        rows = collection.get(ids=ids, include=["documents", "metadatas", "embeddings"])
        saved = {
            key: rows[key].tolist() if hasattr(rows[key], "tolist") else rows[key]
            for key in ("ids", "documents", "metadatas", "embeddings")
        }
        if set(saved["ids"]) != set(ids) or any(
            len(saved[key]) != len(ids) for key in saved
        ):
            raise ValueError("Incomplete backup read: refuse deletion")
    else:
        saved = {"ids": [], "documents": [], "metadatas": [], "embeddings": []}
    atomic_json(
        backup,
        {
            "collection": COLLECTION,
            "model_revision": revision,
            "as_of": today.isoformat(),
            "rows": saved,
        },
        sensitive=True,
    )
    if ids:
        collection.delete(ids=ids)
    return {
        "deleted_chunks": len(ids),
        "backup": str(backup),
        "remaining_chunks": collection.count(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    review = sub.add_parser(
        "review", help="Create human review queue from full-text files"
    )
    review.add_argument("--input", type=Path, action="append", required=True)
    review.add_argument("--output", type=Path, required=True)
    verify = sub.add_parser(
        "verify-approvals", help="Validate exact-hash approval; no Chroma writes"
    )
    verify.add_argument("--input", type=Path, action="append", required=True)
    verify.add_argument("--approvals", type=Path, required=True)
    for op in ("audit", "plan-expiry", "apply-expiry"):
        child = sub.add_parser(op)
        child.add_argument(
            "--path", type=Path, help="Must match CHROMA_PATH when configured"
        )
        if op != "audit":
            child.add_argument("--plan", type=Path, required=True)
        if op == "apply-expiry":
            child.add_argument("--backup", type=Path, required=True)
            child.add_argument("--confirm", required=True)
            child.add_argument("--max-delete", type=int, default=200)
    args = parser.parse_args()
    today = date.today()
    if args.operation == "review":
        report = review_candidates(args.input, today=today)
        atomic_json(args.output, report)
        print(
            json.dumps(
                {"candidates": len(report["candidates"]), "errors": report["errors"]}
            )
        )
        return 1 if report["errors"] else 0
    if args.operation == "verify-approvals":
        notices = validated_approved(args.input, args.approvals, today=today)
        print(json.dumps({"approved": len(notices), "mode": "validation_only"}))
        return 0
    path = resolve_official_path()
    if args.path and args.path.resolve() != path:
        parser.error("Provided path does not match configured CHROMA_PATH")
    collection, meta = open_official_collection(path)
    if args.operation == "audit":
        data = inventory(collection, today=today)
        data.pop("expired_ids")
        data.pop("suspicious_ids")
        data["embedding_revision"] = meta["embedding_revision"]
        print(json.dumps(data, ensure_ascii=False, indent=2))
    elif args.operation == "plan-expiry":
        plan = expiry_plan(
            collection, today=today, model_revision=meta["embedding_revision"]
        )
        atomic_json(args.plan, plan)
        print(
            json.dumps(
                {
                    "expired": plan["proposed_count"],
                    "suspicious": len(plan["suspicious_ids"]),
                    "plan": str(args.plan),
                }
            )
        )
    else:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        if args.max_delete < 0 or args.max_delete > 200:
            parser.error("max-delete must be between 0 and 200")
        result = apply_expiry(
            collection,
            plan,
            today=today,
            revision=meta["embedding_revision"],
            backup=args.backup,
            confirm=args.confirm,
            max_delete=args.max_delete,
        )
        print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
