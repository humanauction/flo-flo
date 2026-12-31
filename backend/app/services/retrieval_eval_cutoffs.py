"""Evaluate one fixed ranking at multiple cutoffs
without re-running retrieval."""

from __future__ import annotations

from typing import Any

from app.services.retrieval_evaluation import EvaluationCase, evaluate_dataset


def evaluate_cutoffs(
    cases: list[EvaluationCase],
    cutoffs: tuple[int, ...] = (3, 8),
) -> dict[str, Any]:
    if not cutoffs or len(cutoffs) != len(set(cutoffs)):
        raise ValueError("Cutoffs must be non-empty and unique")
    return {
        "by_cutoff": {
            str(k): evaluate_dataset(cases, k=k)
            for k in cutoffs
        }
    }
