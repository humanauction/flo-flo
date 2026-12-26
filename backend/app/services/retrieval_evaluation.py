"""Pure, offline retrieval-quality metrics. No database or API access."""

from __future__ import annotations

from typing import Any, TypedDict


class EvaluationCase(TypedDict):
    query_id: str
    retrieved_ids: list[int]
    relevant_headline_ids: list[int]


def _validate_k(k: int) -> None:
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise ValueError("k must be a positive integer")


def _validate_ids(ids: list[int], name: str) -> None:
    if not isinstance(ids, list) or any(
        isinstance(item, bool) or not isinstance(item, int) or item < 1
        for item in ids
    ):
        raise ValueError(f"{name} must contain positive integer IDs")
    if len(ids) != len(set(ids)):
        raise ValueError(f"{name} must not contain duplicate IDs")


def precision_at_k(
        retrieved_ids: list[int],
        relevant_ids: set[int],
        k: int
                   ) -> float:
    """Relevant results in the first k positions divided by k."""
    _validate_k(k)
    _validate_ids(retrieved_ids, "retrieved_ids")
    _validate_ids(list(relevant_ids), "relevant_ids")
    return len(set(retrieved_ids[:k]) & relevant_ids) / k


def recall_at_k(
        retrieved_ids: list[int],
        relevant_ids: set[int],
        k: int
        ) -> float:
    """Fraction of all labelled relevant IDs found in the first k positions."""
    _validate_k(k)
    _validate_ids(retrieved_ids, "retrieved_ids")
    _validate_ids(list(relevant_ids), "relevant_ids")
    if not relevant_ids:
        raise ValueError("relevant_ids must not be empty: recall is undefined")
    return len(set(retrieved_ids[:k]) & relevant_ids) / len(relevant_ids)


def reciprocal_rank(retrieved_ids: list[int],
                    relevant_ids: set[int],
                    k: int
                    ) -> float:
    """Reciprocal rank of first relevant result within k, or zero."""
    _validate_k(k)
    _validate_ids(retrieved_ids, "retrieved_ids")
    _validate_ids(list(relevant_ids), "relevant_ids")
    for rank, headline_id in enumerate(retrieved_ids[:k], start=1):
        if headline_id in relevant_ids:
            return 1.0 / rank
    return 0.0


def evaluate_case(*, retrieved_ids: list[int],
                  relevant_ids: set[int],
                  k: int
                  ) -> dict[str, float]:
    return {
        "precision_at_k": precision_at_k(retrieved_ids, relevant_ids, k),
        "recall_at_k": recall_at_k(retrieved_ids, relevant_ids, k),
        "reciprocal_rank": reciprocal_rank(retrieved_ids, relevant_ids, k),
    }


def evaluate_dataset(cases: list[EvaluationCase], k: int) -> dict[str, Any]:
    """Aggregate macro-averaged metrics over labelled evaluation cases."""
    _validate_k(k)
    if not cases:
        raise ValueError("Evaluation dataset must contain at least one case")

    results: list[dict[str, Any]] = []
    seen_queries: set[str] = set()
    for case in cases:
        query_id = case["query_id"]
        if not isinstance(query_id, str) or not query_id.strip():
            raise ValueError("Each case needs a non-empty query_id")
        if query_id in seen_queries:
            raise ValueError(f"Duplicate query_id: {query_id}")
        seen_queries.add(query_id)
        relevant = case["relevant_headline_ids"]
        _validate_ids(relevant, "relevant_headline_ids")
        metrics = evaluate_case(
            retrieved_ids=case["retrieved_ids"],
            relevant_ids=set(relevant),
            k=k,
        )
        results.append({"query_id": query_id, **metrics})

    count = len(results)
    return {
        "top_k": k,
        "query_count": count,
        "summary": {
            "mean_precision_at_k": sum(
                r["precision_at_k"] for r in results
                                       ) / count,
            "mean_recall_at_k": sum(r["recall_at_k"] for r in results) / count,
            "mrr_at_k": sum(r["reciprocal_rank"] for r in results) / count,
        },
        "cases": results,
    }
