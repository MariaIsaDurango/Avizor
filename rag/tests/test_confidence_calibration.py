"""Calibration tool tests use invented aggregate labels only."""

import pytest

from rag.scripts.evaluate_confidence import evaluate


def test_perfect_confidence():
    result = evaluate([{"confidence": 1.0, "predicted": "red", "actual": "red"}] * 100)
    assert result["ece"] == result["brier_correctness"] == 0
    assert result["representative_sample"] is True


def test_overconfident_wrong():
    result = evaluate([{"confidence": 1.0, "predicted": "red", "actual": "green"}])
    assert result["ece"] == result["brier_correctness"] == 1.0
    assert result["representative_sample"] is False


def test_reject_invalid():
    with pytest.raises(ValueError):
        evaluate([{"confidence": 1.1, "predicted": "red", "actual": "red"}])
