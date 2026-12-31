import pytest

from app.services.retrieval_evaluation import EvaluationCase
from app.services.retrieval_eval_cutoffs import evaluate_cutoffs


def test_cutoffs_three_and_eight():
    cases: list[EvaluationCase] = [
        {
            "query_id": "q1",
            "retrieved_ids": [9, 1, 2, 3],
            "relevant_headline_ids": [1, 3]
        },
    ]
    result = evaluate_cutoffs(cases)
    three = result["by_cutoff"]["3"]["summary"]
    eight = result["by_cutoff"]["8"]["summary"]
    assert three["mean_precision_at_k"] == pytest.approx(1 / 3)
    assert three["mean_recall_at_k"] == pytest.approx(0.5)
    assert three["mrr_at_k"] == pytest.approx(0.5)
    assert eight["mean_precision_at_k"] == pytest.approx(0.25)
    assert eight["mean_recall_at_k"] == pytest.approx(1.0)
    assert eight["mrr_at_k"] == pytest.approx(0.5)


def test_reject_duplicate_cutoffs():
    with pytest.raises(ValueError, match="unique"):
        evaluate_cutoffs([], (3, 3))
