"""Offline evaluation of cosine distance thresholds from independently labeled candidates.

Input CSV columns: query_id, distance, relevant (0 or 1). Include a labeled
candidate even when its distance exceeds the current production threshold.
This evaluates candidate acceptance, NOT end-to-end retriever recall.
"""

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path


def evaluate(rows, thresholds=(0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5)):
    cases = defaultdict(list)
    for row in rows:
        qid = str(row["query_id"]).strip()
        if not qid:
            raise ValueError("Missing query_id")
        distance = float(row["distance"])
        if not math.isfinite(distance) or not 0 <= distance <= 2:
            raise ValueError("Invalid cosine distance")
        relevant = str(row["relevant"]).strip()
        if relevant not in {"0", "1"}:
            raise ValueError("Relevant label must be 0 or 1")
        cases[qid].append((distance, relevant == "1"))
    if not cases:
        raise ValueError("At least one labeled candidate is required")
    # Query-level metric: does any candidate pass? A no-match query must return none.
    positive = sum(any(relevance for _, relevance in group) for group in cases.values())
    negative = len(cases) - positive
    results = []
    for threshold in thresholds:
        if not math.isfinite(threshold) or not 0 <= threshold <= 2:
            raise ValueError("Invalid threshold")
        tp = fp = fn = tn = 0
        candidate_tp = candidate_fp = candidate_fn = 0
        for group in cases.values():
            accepted = [(dist, rel) for dist, rel in group if dist <= threshold]
            has_positive = any(rel for _, rel in group)
            hit = any(rel for _, rel in accepted)
            if has_positive:
                tp += int(hit)
                fn += int(not hit)
            else:
                fp += int(bool(accepted))
                tn += int(not accepted)
            candidate_tp += sum(rel for _, rel in accepted)
            candidate_fp += sum(not rel for _, rel in accepted)
            candidate_fn += sum(rel for dist, rel in group if dist > threshold)
        precision = tp / (tp + fp) if tp + fp else None
        recall = tp / (tp + fn) if tp + fn else None
        candidate_precision = (
            candidate_tp / (candidate_tp + candidate_fp)
            if candidate_tp + candidate_fp
            else None
        )
        candidate_recall_in_pool = (
            candidate_tp / (candidate_tp + candidate_fn)
            if candidate_tp + candidate_fn
            else None
        )
        results.append(
            {
                "threshold": threshold,
                "query_recall": recall,
                "no_match_rejection_rate": tn / negative if negative else None,
                "queries_with_relevant_candidates": positive,
                "queries_without_relevant_candidates": negative,
                "relevant_queries_retrieved": tp,
                "no_match_queries_with_false_positive": fp,
                "accepted_relevant_candidates": candidate_tp,
                "accepted_irrelevant_candidates": candidate_fp,
                "candidate_precision": candidate_precision,
                "candidate_recall_within_labeled_pool": candidate_recall_in_pool,
                "query_success_proxy": precision,
            }
        )
    return {
        "status": "evaluation_only_no_runtime_changes",
        "labeled_queries": len(cases),
        "warning": (
            "Candidate labels cannot estimate end-to-end recall if relevant documents "
            "were never retrieved. Query-level metrics classify a query with any "
            "relevant accepted item as successful, even if it also accepts irrelevant "
            "items. Candidate precision uses all accepted labeled items; labels must "
            "be checked independently. No automatic threshold recommendation."
        ),
        "results": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with args.labels.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if not {"query_id", "distance", "relevant"}.issubset(reader.fieldnames or []):
            parser.error("CSV must contain query_id,distance,relevant")
        result = evaluate(reader)
    report = json.dumps(result, indent=2, ensure_ascii=False)
    if args.output:
        if args.output.exists():
            parser.error("Refusing to overwrite an existing report")
        args.output.write_text(report + "\n", encoding="utf-8")
    else:
        print(report)


if __name__ == "__main__":
    main()
