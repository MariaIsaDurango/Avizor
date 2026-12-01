"""Offline confidence calibration: correctness probability, not fraud probability.

Input JSONL: {"confidence": 0.8, "predicted": "red", "actual": "red"}.
Use a held-out, human-labeled dataset. Never publish raw messages or phones.
Outputs aggregated statistics only; does not modify production thresholds.
"""

import argparse
import json
from pathlib import Path

LABELS = {"green", "amber", "red"}


def evaluate(rows, bins=10):
    if bins < 2:
        raise ValueError("bins must be >= 2")
    if not rows:
        raise ValueError("No labeled examples")
    hist = [{"n": 0, "sum_conf": 0.0, "sum_correct": 0} for _ in range(bins)]
    brier = 0.0
    for row in rows:
        conf = row["confidence"]
        if (
            isinstance(conf, bool)
            or not isinstance(conf, (float, int))
            or not 0 <= conf <= 1
        ):
            raise ValueError("Invalid confidence")
        if row["predicted"] not in LABELS or row["actual"] not in LABELS:
            raise ValueError("Invalid risk label")
        success = int(row["predicted"] == row["actual"])
        brier += (conf - success) ** 2
        bucket = hist[min(int(conf * bins), bins - 1)]
        bucket["n"] += 1
        bucket["sum_conf"] += conf
        bucket["sum_correct"] += success
    n = len(rows)
    detail = [
        {
            "bin": i,
            "count": b["n"],
            "mean_confidence": round(b["sum_conf"] / b["n"], 4),
            "accuracy": round(b["sum_correct"] / b["n"], 4),
        }
        for i, b in enumerate(hist)
        if b["n"]
    ]
    ece = sum(
        b["n"] / n * abs(b["sum_conf"] / b["n"] - b["sum_correct"] / b["n"])
        for b in hist
        if b["n"]
    )
    return {
        "samples": n,
        "accuracy": round(sum(b["sum_correct"] for b in hist) / n, 4),
        "brier_correctness": round(brier / n, 4),
        "ece": round(ece, 4),
        "bins": detail,
        "representative_sample": n >= 100,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", type=Path, required=True, help="Labeled JSONL; no personal content"
    )
    parser.add_argument("--output", type=Path, help="Save aggregate-only report")
    args = parser.parse_args()
    rows = [
        json.loads(line)
        for line in args.input.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    report = evaluate(rows)
    output = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        args.output.write_text(output + "\n", encoding="utf-8")
    print(output)
    if not report["representative_sample"]:
        print("WARNING: fewer than 100 labeled cases; illustrative only")


if __name__ == "__main__":
    main()
