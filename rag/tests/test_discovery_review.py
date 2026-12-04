"""The automated review queue cannot grant permission or ingest content."""

import pytest

from rag.scripts.discovery_review import queue_from_report

URL = "https://www.incibe.es/ciudadania/avisos/ejemplo"


def test_candidate_needs_human_approval():
    result = queue_from_report(
        {
            "mode": "metadata_only",
            "sources": [
                {
                    "source": "incibe",
                    "status": "ok",
                    "new_urls": [URL],
                    "changed_urls": [],
                }
            ],
        }
    )
    assert result["auto_approvals"] == 0
    assert result["candidates"][0]["status"] == "human_review_required"
    assert result["candidates"][0]["auto_approved"] is False


def test_source_failure_produces_alert_not_approval():
    result = queue_from_report(
        {
            "mode": "metadata_only",
            "sources": [
                {"source": "incibe", "status": "failed_or_empty", "new_urls": [URL]}
            ],
        }
    )
    assert result["alerts"] and not result["candidates"]


def test_rejects_malicious_url():
    with pytest.raises(ValueError, match="Non-canonical"):
        queue_from_report(
            {
                "mode": "metadata_only",
                "sources": [
                    {
                        "source": "incibe",
                        "status": "ok",
                        "new_urls": ["https://incibe.es.evil.test/a"],
                    }
                ],
            }
        )
