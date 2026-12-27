"""Validate a versioned, human-labelled retrieval evaluation corpus.

Pure validation: no database connections, network calls or file writes.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


class EvaluationDatasetError(ValueError):
    """Invalid corpus or relevance judgements."""


def _object(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise EvaluationDatasetError(f"{label} must be an object")
    return value


def _string(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise EvaluationDatasetError(f"{label} must be a non-empty string")
    return value.strip()


def _version(value: Any, label: str) -> None:
    if type(value) is not int or value != 1:
        raise EvaluationDatasetError(f"{label} must have version 1")


def validate_evaluation_dataset(
    corpus: dict[str, Any],
    cases: dict[str, Any],
) -> dict[str, int]:
    """Validate schema v1 and return counts; never modify inputs.

    The caller must separately verify that source articles are authentic and
    relevance labels are human-reviewed. Structural validation cannot do that.
    """
    corpus = _object(corpus, "corpus")
    cases = _object(cases, "cases")
    _version(corpus.get("version"), "corpus")
    _version(cases.get("version"), "cases")
    corpus_id = _string(corpus.get("corpus_id"), "corpus_id")
    if cases.get("corpus_id") != corpus_id:
        raise EvaluationDatasetError(
            "cases corpus_id must match corpus corpus_id"
        )

    headlines = corpus.get("headlines")
    queries = cases.get("cases")
    if not isinstance(headlines, list) or not headlines:
        raise EvaluationDatasetError(
            "corpus headlines must be a non-empty list"
        )
    if not isinstance(queries, list) or not queries:
        raise EvaluationDatasetError("cases must be a non-empty list")

    headline_ids: set[str] = set()
    for index, raw in enumerate(headlines):
        row = _object(raw, f"headlines[{index}]")
        eval_id = _string(row.get("eval_id"), f"headlines[{index}].eval_id")
        if eval_id in headline_ids:
            raise EvaluationDatasetError(f"duplicate eval_id: {eval_id}")
        headline_ids.add(eval_id)
        _string(row.get("text"), f"headlines[{index}].text")
        if row.get("is_real") is not True:
            raise EvaluationDatasetError(f"headlines[{index}] must be real")
        source = _string(
            row.get("source_url"),
            f"headlines[{index}].source_url"
        )
        parsed = urlparse(source)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise EvaluationDatasetError(
                f"headlines[{index}].source_url must be an HTTP(S) URL"
            )

    query_ids: set[str] = set()
    for index, raw in enumerate(queries):
        row = _object(raw, f"cases[{index}]")
        query_id = _string(row.get("query_id"), f"cases[{index}].query_id")
        if query_id in query_ids:
            raise EvaluationDatasetError(f"duplicate query_id: {query_id}")
        query_ids.add(query_id)
        _string(row.get("query"), f"cases[{index}].query")
        relevant = row.get("relevant_eval_ids")
        if not isinstance(relevant, list) or not relevant:
            raise EvaluationDatasetError(
                f"cases[{index}].relevant_eval_ids must be non-empty"
            )
        labels = [_string(
            item,
            f"cases[{index}].relevant_eval_ids item"
        ) for item in relevant]

        if len(labels) != len(set(labels)):
            raise EvaluationDatasetError(
                f"duplicate relevance label in {query_id}"
            )
        missing = set(labels) - headline_ids
        if missing:
            raise EvaluationDatasetError(
                f"unknown relevant eval_id in {query_id}: {sorted(missing)}"
            )

    return {"headline_count": len(headlines), "query_count": len(queries)}


def load_evaluation_dataset(
        corpus_path: Path,
        cases_path: Path
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Load JSON and validate it; does not touch the database."""
    try:
        corpus = json.loads(corpus_path.read_text(encoding="utf-8"))
        cases = json.loads(cases_path.read_text(encoding="utf-8"))

    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise EvaluationDatasetError(
            f"Unable to load evaluation JSON: {exc}"
        ) from exc

    validate_evaluation_dataset(corpus, cases)

    return corpus, cases
