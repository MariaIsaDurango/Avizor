"""Offline Phase 4 reputation checks. No outbound traffic or sensitive indicators."""

import argparse
import asyncio
import json
import math
import statistics
import time
from pathlib import Path

from rag.src.reputation.config import Config
from rag.src.reputation.models import Signal
from rag.src.reputation.providers.phishtank import PhishTank
from rag.src.reputation.service import ReputationService, fast_path

TEST_URL = "https://testing.example/phase4"


def inspect_feed(path: Path, *, now: float | None = None) -> dict:
    """Report age and count without exposing feed URLs or reading external services."""
    if not path.is_file():
        return {"status": "missing", "usable_urls": None, "age_hours": None}
    try:
        feed = PhishTank.from_file(path)
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return {"status": "invalid", "usable_urls": None, "age_hours": None}
    now = time.time() if now is None else now
    age = now - feed.loaded_at
    status = "current" if 0 <= age <= feed.max_age else "stale_or_future"
    return {
        "status": status,
        "usable_urls": len(feed.urls),
        "age_hours": round(age / 3600, 3),
        "max_age_hours": round(feed.max_age / 3600, 3),
    }


class SimulatedProvider:
    """Deterministic failure/slow-provider responses, no HTTP client."""

    kinds = ("url",)

    def __init__(self, name: str, delay_ms: float, outcome: str):
        self.name = name
        self.delay_ms = delay_ms
        self.outcome = outcome

    async def check(self, kind, value):
        await asyncio.sleep(self.delay_ms / 1000)
        if self.outcome == "error":
            raise RuntimeError("synthetic_provider_failure")
        if self.outcome == "malicious":
            return Signal(self.name, "malicious", 95, "simulated_positive", ttl=0)
        return Signal(self.name, "no_match", reason="simulated_negative", ttl=0)


def percentile(values: list[float], percentile_rank: float) -> float:
    if not values:
        raise ValueError("No samples")
    if not 0 <= percentile_rank <= 100:
        raise ValueError("Invalid percentile")
    values = sorted(values)
    position = (len(values) - 1) * percentile_rank / 100
    left = math.floor(position)
    right = math.ceil(position)
    return values[left] + (values[right] - values[left]) * (position - left)


async def benchmark(
    *, samples: int = 20, concurrency: int = 4, budget_ms: int = 100
) -> dict:
    """Run bounded local simulated checks; not production throughput or provider SLA."""
    if not 1 <= samples <= 200 or not 1 <= concurrency <= 20:
        raise ValueError("Samples or concurrency out of supported range")
    if not 1 <= budget_ms <= 350:
        raise ValueError("Budget out of supported range")
    semaphore = asyncio.Semaphore(concurrency)
    durations = []
    counts = {"malicious": 0, "provider_failed": 0, "deadline_exceeded": 0}
    preserved = 0

    async def one_run():
        nonlocal preserved
        async with semaphore:
            service = ReputationService(
                [
                    SimulatedProvider("fast_fixture", 0, "malicious"),
                    SimulatedProvider("error_fixture", 0, "error"),
                    SimulatedProvider("slow_fixture", budget_ms + 100, "no_match"),
                ],
                Config(budget_ms=budget_ms),
            )

            async def classify():
                return {"risk_level": "amber"}

            classification, result = await fast_path(
                classify, service, [("url", TEST_URL)]
            )
            preserved += classification == {"risk_level": "amber"}
            durations.append(result.elapsed_ms)
            for signal in result.signals:
                if signal.status == "malicious":
                    counts["malicious"] += 1
                if signal.reason in counts:
                    counts[signal.reason] += 1

    await asyncio.gather(*(one_run() for _ in range(samples)))
    return {
        "mode": "offline_simulated_not_production",
        "samples": samples,
        "concurrency": concurrency,
        "budget_ms": budget_ms,
        "p50_ms": round(statistics.median(durations), 3),
        "p95_ms": round(percentile(durations, 95), 3),
        "max_ms": round(max(durations), 3),
        "baseline_preserved": preserved,
        "signal_counts": counts,
        "warning": (
            "Simulated provider delays only; cannot establish Railway, real API, "
            "mobile, ML, or end-to-end p95."
        ),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    feed = sub.add_parser("feed", help="Inspect local feed path and mtime only")
    feed.add_argument(
        "--path", type=Path, default=Path("rag/data/reputation/online-valid.json")
    )
    perf = sub.add_parser("simulate", help="Simulate 3 provider outcomes locally")
    perf.add_argument("--samples", type=int, default=20)
    perf.add_argument("--concurrency", type=int, default=4)
    perf.add_argument("--budget-ms", type=int, default=100)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        result = (
            inspect_feed(args.path)
            if args.action == "feed"
            else asyncio.run(
                benchmark(
                    samples=args.samples,
                    concurrency=args.concurrency,
                    budget_ms=args.budget_ms,
                )
            )
        )
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    payload = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.output is not None:
        args.output.write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
