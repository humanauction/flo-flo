"""Offline safety and snapshot checks for the evaluation loader."""

import copy

import pytest

from scripts.load_retrieval_eval_corpus import (
    fingerprint,
    validate_snapshot,
    validate_target_url,
)
from app.config import settings


@pytest.fixture
def example(monkeypatch):
    monkeypatch.setattr(settings, "embedding_model", "test-model")
    monkeypatch.setattr(settings, "embedding_dim", 3)
    corpus = {
        "version": 1, "corpus_id": "pilot", "headlines": [{"eval_id": "h1"}]
    }
    cases = {"version": 1, "corpus_id": "pilot", "cases": [{"query_id": "q1"}]}
    snapshot = {
        "version": 1,
        "corpus_id": "pilot",
        "corpus_sha256": fingerprint(corpus),
        "cases_sha256": fingerprint(cases),
        "embedding_model": "test-model",
        "embedding_dim": 3,
        "headline_vectors": {"h1": [1.0, 0.0, 0.0]},
        "query_vectors": {"q1": [0.0, 1.0, 0.0]},
    }
    return corpus, cases, snapshot


def test_valid_snapshot(example):
    validate_snapshot(*example)


def test_changed_corpus_rejected(example):
    corpus, cases, snapshot = example
    changed = copy.deepcopy(corpus)
    changed["headlines"][0]["eval_id"] = "h2"
    with pytest.raises(ValueError, match="fingerprint"):
        validate_snapshot(changed, cases, snapshot)


def test_wrong_model_rejected(example):
    corpus, cases, snapshot = example
    snapshot["embedding_model"] = "other"
    with pytest.raises(ValueError, match="model"):
        validate_snapshot(corpus, cases, snapshot)


def test_zero_vector_rejected(example):
    corpus, cases, snapshot = example
    snapshot["headline_vectors"]["h1"] = [0.0, 0.0, 0.0]
    with pytest.raises(ValueError, match="Invalid headline"):
        validate_snapshot(corpus, cases, snapshot)


def test_missing_query_embedding_rejected(example):
    corpus, cases, snapshot = example
    snapshot["query_vectors"] = {}
    with pytest.raises(ValueError, match="query IDs"):
        validate_snapshot(corpus, cases, snapshot)


@pytest.mark.parametrize(
        "database", ["floridaman", "floridaman_test", "postgres"]
)
def test_non_eval_database_rejected(database):
    with pytest.raises(RuntimeError, match="floridaman_eval"):
        validate_target_url(
            f"postgresql://user@localhost:5432/{database}",
            "postgresql://user@localhost:5432/floridaman",
        )


def test_eval_database_url_allowed():
    validate_target_url(
        "postgresql://user@localhost:5432/floridaman_eval",
        "postgresql://user@localhost:5432/floridaman",
    )
