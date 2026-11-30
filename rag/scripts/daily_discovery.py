"""Daily, metadata-only discovery. Does not grant reuse or modify ChromaDB."""

import argparse
import json
import os
from datetime import UTC, date, datetime
from pathlib import Path

import httpx

from rag.src.scrapers.common import SafeFetcher
from rag.src.scrapers.run_scrapers import SOURCES, scrape_source


def load_snapshot(path: Path, source: str) -> list[dict]:
    """Use a prior report only for comparisons; never trust it for approvals."""
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise TypeError(f"Invalid previous snapshot for {source}")
    if any(not isinstance(x, dict) or x.get("source") != source for x in data):
        raise ValueError(f"Unexpected source in previous snapshot for {source}")
    return data


def compare(previous: list[dict], current: list[dict]) -> dict:
    """Compare URL and metadata hash; never mistake discovery for permission."""
    old = {x["url"]: x.get("metadata_hash") for x in previous}
    new = {x["url"]: x.get("metadata_hash") for x in current}
    return {
        "new_urls": sorted(new.keys() - old.keys()),
        "changed_urls": sorted(
            url for url in new.keys() & old.keys() if new[url] != old[url]
        ),
        "not_seen_today": sorted(old.keys() - new.keys()),
    }


def save_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def collect(
    *,
    output: Path,
    previous_dir: Path,
    limit: int,
    max_pages: int,
    accept_police_cookies: bool = False,
    today: date | None = None,
    client=None,
    scraper=scrape_source,
) -> dict:
    """Fetch independently per source. Never erase last good snapshots on failure."""
    today = today or date.today()
    summary = {
        "run_at": datetime.now(UTC).isoformat(),
        "mode": "metadata_only",
        "indexing": "disabled",
        "sources": [],
        "attention_required": False,
    }
    owns_client = client is None
    if owns_client:
        client = httpx.Client(timeout=httpx.Timeout(20.0), follow_redirects=False)
    try:
        for name, source in SOURCES.items():
            previous_path = previous_dir / f"{name}.json"
            current_path = output / "snapshots" / f"{name}.json"
            record = {"source": name, "status": "unknown", "approved": False}
            try:
                previous = load_snapshot(previous_path, name)
                if name == "policia_nacional" and not accept_police_cookies:
                    record.update(
                        status="skipped_needs_cookie_consent",
                        previous_count=len(previous),
                    )
                    summary["attention_required"] = True
                    summary["sources"].append(record)
                    continue
                fetcher = SafeFetcher(
                    client, accept_police_cookies=accept_police_cookies
                )
                notices, report = scraper(
                    source, fetcher, limit=limit, max_pages=max_pages, today=today
                )
                current = [n.to_dict() for n in notices]
                record.update(report)
                record.update(compare(previous, current))
                if report["errors"] or not current:
                    record["status"] = "failed_or_empty"
                    summary["attention_required"] = True
                    # Preserve last good snapshot: never publish an empty result.
                    if previous:
                        save_json(current_path, previous)
                else:
                    record["status"] = "ok"
                    save_json(current_path, current)
                    if previous and len(current) == 0:
                        summary["attention_required"] = True
                    if previous and len(current) < len(previous):
                        record["warning"] = "partial_discovery_or_old_notices"
                        summary["attention_required"] = True
            except (
                ValueError,
                KeyError,
                TypeError,
                OSError,
                RuntimeError,
                httpx.HTTPError,
            ) as exc:
                # Avoid logging exception messages: external URLs or response contents may be sensitive.
                record.update(status="error", error_type=type(exc).__name__)
                summary["attention_required"] = True
            summary["sources"].append(record)
    finally:
        if owns_client:
            client.close()
    save_json(output / "report.json", summary)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--previous-dir", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--max-pages", type=int, default=20)
    args = parser.parse_args()
    if not 1 <= args.limit <= 50 or not 1 <= args.max_pages <= 40:
        parser.error("limit must be 1..50 and max-pages 1..40")
    consent = os.getenv("AVIZOR_ACCEPT_POLICE_COOKIES", "").lower() == "true"
    report = collect(
        output=args.output,
        previous_dir=args.previous_dir,
        limit=args.limit,
        max_pages=args.max_pages,
        accept_police_cookies=consent,
    )
    for item in report["sources"]:
        print(
            f"{item['source']}: {item['status']} ({item.get('unique_recent', 0)} found)"
        )
    print(
        "ATTENTION REQUIRED" if report["attention_required"] else "Discovery completed"
    )
    return 1 if report["attention_required"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
