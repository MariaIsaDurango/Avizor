# Phase 2B — official corpus review and guarded maintenance

**Parent branch:** `feat/rag-daily-knowledge-update`. Depends on phase 1 and phase 2A. No changes to backend APIs, mobile, scrapers or existing Chroma ingestion logic.

## What this provides (and does not)

- `rag/scripts/corpus_maintenance.py review` generates a **metadata-only human review queue** from full-text scraper exports. Validates canonical source URL, body/hash, publication and scrape dates and presence of a reuse reference. It **never auto-approves** reuse, categorization or inclusion. Invalid records are reported by record number and error type only.
- `verify-approvals` uses the project's existing `Notice.from_record` and `load_notices` to validate an **independently reviewed URL + exact-hash** permission/classification manifest. Any unapproved record blocks the whole batch. No Chroma write.
- The **existing** `rag.src.ingestion.pipeline` remains the only ingestion implementation. To index approved full texts on the machine that owns persistent Chroma, run:

```bash
# First verify permissions; approved.json must be human-reviewed and NOT committed.
PYTHONPATH=. python -m rag.scripts.corpus_maintenance verify-approvals \
  --input /secure/official-articles.json --approvals /secure/approved.json
# ONLY INSIDE the persistence-owning environment, after backup and CHROMA_PATH check:
PYTHONPATH=. python -m rag.src.ingestion.pipeline \
  --input /secure/official-articles.json --approvals /secure/approved.json \
  --revision <DEPLOYED_E5_MODEL_REVISION>
```

- `audit` reads the existing `official_notices` collection and prints aggregate counts per official source and the *model revision*. **No text, URLs, embeddings or personal information** are logged. It fails instead of creating an empty collection when the volume is missing.
- `plan-expiry` builds a **dry-run** manifest of records older than the existing 24-month cutoff, based exclusively on **stored publication dates**, never on a missing scraper listing. Suspicious metadata prevents all deletion.
- `apply-expiry` requires that the dry run has the current date, unchanged model revision and an exact metadata fingerprint of the whole collection, a unique output backup path, a hard limit on items, and explicit confirmation. It writes the IDs, documents, metadatas and embeddings of deleted chunks into a mode-0600 recovery file **before** calling Chroma delete. **Do not place that sensitive backup in the repository or GitHub Actions artifacts.** A restore utility is intentionally not automated; validate recovery on a staging copy before production use.

```bash
# READ-ONLY on a production shell with the correct CHROMA_PATH:
PYTHONPATH=. python -m rag.scripts.corpus_maintenance audit
PYTHONPATH=. python -m rag.scripts.corpus_maintenance plan-expiry --plan /secure/expiry-plan.json
# Mutating operation: do not run without staging restoration test, a volume backup,
# change-window approval and proof that CHROMA_PATH points to the intended volume.
PYTHONPATH=. python -m rag.scripts.corpus_maintenance apply-expiry \
  --plan /secure/expiry-plan.json --backup /secure/expired-recovery.json \
  --confirm REMOVE_EXPIRED_WITH_BACKUP
```

## Operational boundaries that cannot be certified from a repository snapshot

1. The GitHub-hosted daily discovery job **does not share** Railway's local filesystem. CHROMA_PATH equality is not volume identity. Choose a controlled execution inside the Railway volume/sidecar, or a separately secured corpus transfer. Do not mount raw Chroma over a public network or run the ingestion against a transient GitHub runner.
2. The discovery job is **metadata-only**. Full text and source permissions must be obtained and verified separately. A daily GitHub job must not set `rag_allowed: true` or publish new text solely because a URL is official. The exact-hash approval manifest is a human decision.
3. The pruning command is **manual and guarded**, not scheduled. Turn it into an automatic job only after the staging restore test and approval of the backup/retention policy.
4. CI testing is not production evidence. Run `audit` in Railway to verify that INCIBE, OSI and Banco de España content actually exists, with expected URL counts, model revision and persistent mounted path. It counts indexed chunks and URLs, not necessarily complete source articles; confirming entire texts requires controlled source-to-index checks.
5. For existing data, read-only `audit` is safe. For permission to reuse a publisher's content commercially, consult and record the actual provider terms. Keep the approved full-text documents and approval files outside git and outside unprotected GitHub artifacts.
6. Existing `rag/src/ingestion/pipeline.py` must be run with the precise revision of the deployed E5 model, or its collection validation will refuse the operation. Do not upgrade E5 revision silently.

## Local checks

```bash
PYTHONPATH=backend:. python -m pytest rag/tests -q -rs
ruff check rag
ruff format --check rag/scripts/corpus_maintenance.py rag/tests/test_corpus_maintenance.py
```

This completes **review queue + guarded maintenance utilities**, not fully unattended production updates. The remaining production gate is Railway persistent-storage verification, approved snapshot delivery and deployment-controlled scheduling.
