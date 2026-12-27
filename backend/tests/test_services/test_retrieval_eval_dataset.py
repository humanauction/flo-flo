"""Offline structural tests. Synthetic records not verified real headlines."""

import copy
import json

import pytest

from app.services.retrieval_eval_dataset import (
    EvaluationDatasetError,
    load_evaluation_dataset,
    validate_evaluation_dataset,
)


@pytest.fixture
def sample():
    corpus = {
        "version": 1,
        "corpus_id": "fixture-v1",
        "headlines": [
            {
                "eval_id": "h001",
                "text": "Example headline for validation",
                "source_url": "https://example.org/1",
                "is_real": True
            },
            {
                "eval_id": "h002",
                "text": "Another example for validation",
                "source_url": "https://example.org/2",
                "is_real": True
            },
        ],
    }
    cases = {
        "version": 1,
        "corpus_id": "fixture-v1",
        "cases": [{
            "query_id": "q001",
            "query": "example topic",
            "relevant_eval_ids": ["h001"]
        }],
    }
    return corpus, cases


def test_valid_dataset_and_immutability(sample):
    corpus, cases = sample
    original = copy.deepcopy(sample)
    assert validate_evaluation_dataset(corpus, cases) == {
        "headline_count": 2,
        "query_count": 1
    }
    assert sample == original


def test_duplicate_headline_id_rejected(sample):
    corpus, cases = sample
    corpus["headlines"][1]["eval_id"] = "h001"
    with pytest.raises(EvaluationDatasetError, match="duplicate eval_id"):
        validate_evaluation_dataset(corpus, cases)


def test_unknown_relevance_label_rejected(sample):
    corpus, cases = sample
    cases["cases"][0]["relevant_eval_ids"] = ["missing"]
    with pytest.raises(
        EvaluationDatasetError,
        match="unknown relevant eval_id"
    ):
        validate_evaluation_dataset(corpus, cases)


def test_duplicate_relevance_label_rejected(sample):
    corpus, cases = sample
    cases["cases"][0]["relevant_eval_ids"] = ["h001", "h001"]
    with pytest.raises(EvaluationDatasetError, match="duplicate relevance"):
        validate_evaluation_dataset(corpus, cases)


def test_duplicate_query_id_rejected(sample):
    corpus, cases = sample
    cases["cases"].append(copy.deepcopy(cases["cases"][0]))
    with pytest.raises(EvaluationDatasetError, match="duplicate query_id"):
        validate_evaluation_dataset(corpus, cases)


def test_mismatched_corpus_id_rejected(sample):
    corpus, cases = sample
    cases["corpus_id"] = "other"
    with pytest.raises(EvaluationDatasetError, match="must match"):
        validate_evaluation_dataset(corpus, cases)


@pytest.mark.parametrize("version", [0, 2, True, "1"])
def test_invalid_schema_version_rejected(sample, version):
    corpus, cases = sample
    corpus["version"] = version
    with pytest.raises(EvaluationDatasetError, match="version 1"):
        validate_evaluation_dataset(corpus, cases)


def test_empty_headlines_rejected(sample):
    corpus, cases = sample
    corpus["headlines"] = []
    with pytest.raises(EvaluationDatasetError, match="non-empty list"):
        validate_evaluation_dataset(corpus, cases)


def test_empty_cases_rejected(sample):
    corpus, cases = sample
    cases["cases"] = []
    with pytest.raises(EvaluationDatasetError, match="non-empty list"):
        validate_evaluation_dataset(corpus, cases)


def test_empty_relevance_labels_rejected(sample):
    corpus, cases = sample
    cases["cases"][0]["relevant_eval_ids"] = []
    with pytest.raises(EvaluationDatasetError, match="must be non-empty"):
        validate_evaluation_dataset(corpus, cases)


def test_fake_headline_rejected(sample):
    corpus, cases = sample
    corpus["headlines"][0]["is_real"] = False
    with pytest.raises(EvaluationDatasetError, match="must be real"):
        validate_evaluation_dataset(corpus, cases)


def test_bad_source_url_rejected(sample):
    corpus, cases = sample
    corpus["headlines"][0]["source_url"] = "not-a-url"
    with pytest.raises(EvaluationDatasetError, match="HTTP"):
        validate_evaluation_dataset(corpus, cases)


def test_blank_query_rejected(sample):
    corpus, cases = sample
    cases["cases"][0]["query"] = " "
    with pytest.raises(EvaluationDatasetError, match="non-empty string"):
        validate_evaluation_dataset(corpus, cases)


def test_load_from_json_files(sample, tmp_path):
    corpus, cases = sample
    corpus_path = tmp_path / "corpus.json"
    cases_path = tmp_path / "cases.json"
    corpus_path.write_text(json.dumps(corpus), encoding="utf-8")
    cases_path.write_text(json.dumps(cases), encoding="utf-8")
    assert load_evaluation_dataset(corpus_path, cases_path) == (corpus, cases)


def test_malformed_json_rejected(sample, tmp_path):
    corpus_path = tmp_path / "corpus.json"
    cases_path = tmp_path / "cases.json"
    corpus_path.write_text("{bad", encoding="utf-8")
    cases_path.write_text(json.dumps(sample[1]), encoding="utf-8")
    with pytest.raises(EvaluationDatasetError, match="Unable to load"):
        load_evaluation_dataset(corpus_path, cases_path)
