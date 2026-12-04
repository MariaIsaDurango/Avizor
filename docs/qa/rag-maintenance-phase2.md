# RAG Phase 2 — discovery automation (safe first part)

**Parent PR:** #219. **Branch:** `feat/rag-daily-knowledge-update`. This phase depends on the incremental embedding changes from Phase 1.

## What the included workflow does

`.github/workflows/rag-daily-discovery.yml` runs twice according to UTC (05:00 and 06:00) and checks Europe/Madrid locally, to select **07:00 Madrid** through daylight saving changes. GitHub-hosted scheduled workflows are *best effort*: actual start may be delayed or dropped, so this is not a guaranteed wall-clock SLA. Manual `workflow_dispatch` also works. The workflow becomes scheduled only after its YAML is in the repository's **default branch**; a feature branch PR does not activate the schedule by itself.

On an eligible run, the runner installs **scraper-only** dependencies, reads the latest cached metadata snapshots if available, discovers from the four configured sources, writes a JSON report, and uploads a 14-day report artifact. Source results are isolated: one site's error will not prevent attempting the others. A failed or empty run never replaces an existing nonempty metadata snapshot. Changed/new URLs are presented for review; a URL not seen on a bounded scrape is not automatically considered removed or expired. Errors or zero discoveries produce a failing check to alert repository maintainers (configure Actions notifications).

**Policía Nacional:** the AJAX page uses cookies. It is not scraped by this workflow unless repository variable `AVIZOR_ACCEPT_POLICE_COOKIES=true` has been deliberately set after permission/policy review. Without that approval the job will emit an explicit warning. Other sources operate in **metadata-only mode**; no complete article bodies or approvals are generated automatically. The configured Banco de España indexes retain multiple official fallback routes, but may break on HTML changes. In that case the job signals failure; it must not silently turn a zero result into success. Seed lists are supported by the existing `run_scrapers.py` for **reviewed single-source manual recovery**, not automatic acceptance.

This workflow **does not** access Railway, change `CHROMA_PATH`, index new documents, remove existing documents, or assert a right to reuse publisher text. The `.cache` directory is GitHub Actions cache (ephemeral, subject to eviction), not a persistent canonical state. Cache failures may cause false first-run deltas; preserve outputs elsewhere for reliable history.

## Manual review and deployment — NOT automated yet

1. Review the report artifact and candidate official URLs. Check completeness, legal reuse conditions, metadata and source authenticity.
2. Obtain full text by running the existing `run_scrapers.py --source ... --reuse-reference ... --save` **only** if the team's current source permission policy supports that usage. Human review must confirm the exact document text/hash and labels.
3. Create and approve the URL-and-exact-hash manifest. The existing official ingestion `Notice.from_record` rejects absent/mismatched approvals; metadata-only Policía documents remain non-indexable.
4. **Before deploying**, inspect Railway's volume mount, `CHROMA_PATH`, collection count, and model revision with a read-only diagnostic. A GitHub-hosted runner has a different filesystem and cannot write to Railway's local ChromaDB simply by defining the same environment variable.
5. The team must select a controlled update mechanism *inside the persistent Railway environment* (or a secured, versioned corpus export/import), and run it only against approved documents. Avoid introducing a network-exposed raw Chroma service.
6. Expiration cleanup must be implemented as a separate guarded maintenance operation: dry run / explicit approval / backup / atomic or recoverable delete. Never infer expiry from a failed scraper or a missing listing result.

## Local checks

```bash
PYTHONPATH=backend:. python -m pytest rag/tests/test_daily_discovery.py -q
ruff check rag/scripts/daily_discovery.py rag/tests/test_daily_discovery.py
ruff format --check rag/scripts/daily_discovery.py rag/tests/test_daily_discovery.py
```

Manual local execution (connects to actual public source sites; obey robots/rate limits):

```bash
PYTHONPATH=. python -m rag.scripts.daily_discovery --output /tmp/avizor-discovery-new --previous-dir /tmp/avizor-discovery-previous
```

Next required delivery: secure, approved ingestion/expiry operation in the actual Railway persistence context, validation of corpus and publisher policies, and production monitoring. **Do not describe this discovery-only workflow as fully automatic Chroma knowledge synchronization.**
