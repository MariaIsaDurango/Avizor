"""Turn daily discovery reports into an unapproved, metadata-only review queue."""

import argparse
import json
from pathlib import Path

from rag.src.ingestion.models import official_url


def queue_from_report(report: dict) -> dict:
    if report.get("mode") != "metadata_only":
        raise ValueError("Only metadata-only discovery reports are supported")
    candidates = []
    alerts = []
    for source in report.get("sources", []):
        name = source.get("source")
        status = source.get("status")
        if status != "ok":
            alerts.append({"source": name, "status": status})
            continue
        for change in ("new_urls", "changed_urls"):
            for url in source.get(change, []):
                if not isinstance(url, str) or not official_url(name, url):
                    raise ValueError("Non-canonical discovered URL")
                candidates.append(
                    {
                        "source": name,
                        "url": url,
                        "reason": change,
                        "status": "human_review_required",
                        "auto_approved": False,
                    }
                )
        if source.get("warning"):
            alerts.append({"source": name, "status": "partial_discovery"})
    return {
        "mode": "review_queue_only",
        "auto_approvals": 0,
        "candidates": sorted(candidates, key=lambda x: (x["source"], x["url"])),
        "alerts": alerts,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = json.loads(args.report.read_text(encoding="utf-8"))
    result = queue_from_report(source)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        json.dumps(
            {"candidates": len(result["candidates"]), "alerts": len(result["alerts"])}
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
