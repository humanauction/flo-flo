"""Offline tests use synthetic IDs. Arithmetic only, not RAG ground truth."""

import pytest

from app.services.retrieval_evaluation import (
    EvaluationCase,
    evaluate_case,
    evaluate_dataset,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)


def test_precision_at_k():
    assert precision_at_k([1, 2, 3, 4], {1, 3, 5}, 4) == pytest.approx(0.5)


def test_recall_at_k():
    assert recall_at_k([1, 2, 3, 4], {1, 3, 5}, 4) == pytest.approx(2 / 3)


def test_reciprocal_rank_at_k():
    assert reciprocal_rank([2, 3, 1, 4], {1, 5}, 4) == pytest.approx(1 / 3)
    assert reciprocal_rank([2, 3, 1, 4], {1, 5}, 2) == 0.0


def test_no_relevant_results_retrieved():
    assert evaluate_case(
        retrieved_ids=[1, 2, 3],
        relevant_ids={4, 5},
        k=3
    ) == {
        "precision_at_k": 0.0,
        "recall_at_k": 0.0,
        "reciprocal_rank": 0.0,
    }


def test_dataset_aggregation():
    cases: list[EvaluationCase] = [
        {"query_id": "q001", "retrieved_ids": [1, 2, 3],
         "relevant_headline_ids": [1, 3]
         },
        {"query_id": "q002", "retrieved_ids": [4, 5, 6],
         "relevant_headline_ids": [5]
         },
    ]
    result = evaluate_dataset(cases, k=3)
    assert result["query_count"] == 2
    assert result["summary"]["mean_precision_at_k"] == pytest.approx(0.5)
    assert result["summary"]["mean_recall_at_k"] == pytest.approx(1.0)
    assert result["summary"]["mrr_at_k"] == pytest.approx(0.75)


def test_empty_dataset_rejected():
    with pytest.raises(ValueError, match="at least one"):
        evaluate_dataset([], k=8)


@pytest.mark.parametrize("k", [0, -1, True, 2.5])
def test_invalid_k_rejected(k):
    with pytest.raises(ValueError, match="positive integer"):
        precision_at_k([1], {1}, k)


def test_empty_relevance_labels_rejected():
    with pytest.raises(ValueError, match="undefined"):
        recall_at_k([1], set(), 8)


def test_duplicate_retrieved_ids_rejected():
    with pytest.raises(ValueError, match="duplicate"):
        evaluate_case(retrieved_ids=[1, 1], relevant_ids={1}, k=2)


def test_duplicate_query_ids_rejected():
    cases: list[EvaluationCase] = [
        {"query_id": "q1", "retrieved_ids": [1], "relevant_headline_ids": [1]},
        {"query_id": "q1", "retrieved_ids": [2], "relevant_headline_ids": [2]},
    ]
    with pytest.raises(ValueError, match="Duplicate query_id"):
        evaluate_dataset(cases, k=8)
