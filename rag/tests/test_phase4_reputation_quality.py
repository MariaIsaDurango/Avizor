"""Offline and deterministic Phase 4 QA; never sends requests to providers."""

import asyncio
import json
import os

import pytest

from rag.scripts.audit_reputation_phase4 import benchmark, inspect_feed, percentile
from rag.src.reputation.providers.phishtank import PhishTank


def test_feed_missing(tmp_path):
    assert inspect_feed(tmp_path / "absent.json")["status"] == "missing"


def test_feed_rejects_bad_snapshot(tmp_path):
    path = tmp_path / "feed.json"
    path.write_text("[]", encoding="utf-8")
    assert inspect_feed(path)["status"] == "invalid"


def test_feed_current_and_stale(tmp_path):
    path = tmp_path / "feed.json"
    path.write_text(
        json.dumps(
            [{"verified": "yes", "online": "yes", "url": "https://testing.example/"}]
        ),
        encoding="utf-8",
    )
    os.utime(path, (1000, 1000))
    current = inspect_feed(path, now=1000 + 2 * 3600)
    stale = inspect_feed(path, now=1000 + 25 * 3600)
    future = inspect_feed(path, now=999)
    assert current["status"] == "current"
    assert stale["status"] == future["status"] == "stale_or_future"
    assert current["usable_urls"] == 1
    assert "testing.example" not in str(current)


def test_phishtank_stale_provider_is_unavailable():
    provider = PhishTank(["https://testing.example/"], 1000, clock=lambda: 1000 + 90000)
    signal = asyncio.run(provider.check("url", "https://testing.example/"))
    assert signal.status == "unavailable"
    assert signal.reason == "stale_snapshot"


def test_percentiles_interpolate():
    assert percentile([10, 20, 30, 40, 50], 50) == 30
    assert percentile([10, 20, 30, 40, 50], 95) == pytest.approx(48)
    with pytest.raises(ValueError):
        percentile([], 95)


def test_simulated_concurrent_fallback_and_deadline():
    report = asyncio.run(benchmark(samples=5, concurrency=3, budget_ms=25))
    assert report["mode"] == "offline_simulated_not_production"
    assert report["baseline_preserved"] == 5
    assert report["signal_counts"] == {
        "malicious": 5,
        "provider_failed": 5,
        "deadline_exceeded": 5,
    }
    assert 0 <= report["p50_ms"] <= report["p95_ms"] <= report["max_ms"]
    assert report["max_ms"] < 300  # generous bound, not a production SLA


def test_invalid_benchmark_parameters():
    for params in ({"samples": 0}, {"concurrency": 0}, {"budget_ms": 351}):
        with pytest.raises(ValueError):
            asyncio.run(benchmark(**params))
