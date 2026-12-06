"""Compare read-only corpus audits from local and deployed environments.

Both audit JSON reports must be generated independently in their own environment.
Only summary metadata is compared; matching summaries are not proof of full-text integrity.
"""

import argparse
import json
from pathlib import Path

FIELDS = (
    "chunks",
    "distinct_urls",
    "chunks_per_source",
    "fingerprint",
    "embedding_revision",
)


def compare(local, remote):
    missing = [key for key in FIELDS if key not in local or key not in remote]
    if missing:
        raise ValueError("Missing required audit fields: " + ", ".join(missing))
    checks = {key: local[key] == remote[key] for key in FIELDS}
    return {
        "all_summary_fields_match": all(checks.values()),
        "checks": checks,
        "local_counts": {
            key: local[key] for key in ("chunks", "distinct_urls", "chunks_per_source")
        },
        "remote_counts": {
            key: remote[key] for key in ("chunks", "distinct_urls", "chunks_per_source")
        },
        "warning": "Matching fingerprints suggest matching inventories; this does not demonstrate Railway persistence, service connectivity, or complete original texts.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", type=Path, required=True)
    parser.add_argument("--remote", type=Path, required=True)
    args = parser.parse_args()
    local = json.loads(args.local.read_text(encoding="utf-8"))
    remote = json.loads(args.remote.read_text(encoding="utf-8"))
    print(json.dumps(compare(local, remote), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
