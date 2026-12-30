"""One-time, guarded loader for a dedicated floridaman_eval database.

Prerequisites: create floridaman_eval separately, en pgvector, apply Alembic
migrations, and grant this loader a role restricted to that database.

Run from backend/ with EVAL_DATABASE_URL set. Never targets floridaman_test.
The loader refuses nonempty headline tables and never deletes existing data.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.config import settings
from app.services.retrieval_eval_dataset import load_evaluation_dataset

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
EXPECTED_DB = "floridaman_eval"


def fingerprint(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=True).encode("utf-8")
    ).hexdigest()


def validate_snapshot(
    corpus: dict[str, Any], cases: dict[str, Any], snapshot: dict[str, Any]
) -> None:
    """Fail before connecting if the frozen vectors do not match the corpus."""
    if (
        snapshot.get("version") != 1
        or snapshot.get("corpus_id") != corpus["corpus_id"]
    ):
        raise ValueError("Snapshot version/corpus mismatch")

    if snapshot.get("corpus_sha256") != fingerprint(corpus):
        raise ValueError("Snapshot corpus fingerprint mismatch")

    if snapshot.get("cases_sha256") != fingerprint(cases):
        raise ValueError("Snapshot cases fingerprint mismatch")

    if snapshot.get("embedding_model") != settings.embedding_model:
        raise ValueError("Embedding model does not match configured model")
    dim = snapshot.get("embedding_dim")

    if type(dim) is not int or dim != settings.embedding_dim:
        raise ValueError("Embedding dimension mismatch")
    expected = {row["eval_id"] for row in corpus["headlines"]}
    vectors = snapshot.get("headline_vectors")

    if not isinstance(vectors, dict) or set(vectors) != expected:
        raise ValueError("Frozen headline IDs mismatch")
    queries = snapshot.get("query_vectors")

    if not isinstance(queries, dict) or set(queries) != {
        case["query_id"] for case in cases["cases"]
    }:
        raise ValueError("Frozen query IDs mismatch")

    for name, group in (("headline", vectors), ("query", queries)):
        for key, vector in group.items():
            if (
                not isinstance(vector, list)
                or len(vector) != dim
                or not all(
                    type(x) in (float, int)
                    and math.isfinite(x) for x in vector
                )
                or not any(x != 0 for x in vector)
            ):
                raise ValueError(f"Invalid {name} embedding: {key}")


def validate_target_url(dsn: str, application_dsn: str) -> None:
    url = make_url(dsn)
    app_url = make_url(application_dsn)
    if url.get_backend_name() != "postgresql" or url.database != EXPECTED_DB:
        raise RuntimeError("Loader requires PostgreSQL floridaman_eval")
    if (url.host, url.port, url.database) == (
        app_url.host, app_url.port, app_url.database
    ):
        raise RuntimeError("Loader cannot target the application database")


def main() -> None:
    corpus, cases = load_evaluation_dataset(
        FIXTURES / "retrieval_eval_corpus.json",
        FIXTURES / "retrieval_eval_cases.json",
    )
    snapshot = json.loads(
        (
            FIXTURES / "retrieval_eval_embeddings.json"
        ).read_text(encoding="utf-8")
    )
    validate_snapshot(corpus, cases, snapshot)

    dsn = os.getenv("EVAL_DATABASE_URL")
    if not dsn:
        raise RuntimeError("EVAL_DATABASE_URL must be explicitly configured")
    validate_target_url(dsn, settings.database_url)

    engine = create_engine(dsn)
    try:
        # One transaction: all inserts commit together or none do.
        with engine.begin() as conn:
            actual = conn.execute(text(
                "SELECT current_database()")
            ).scalar_one()
            if actual != EXPECTED_DB:
                raise RuntimeError("Connected to an unexpected database")
            # Prevent simultaneous loaders and avoid partial/duplicate imports.
            conn.execute(text("SELECT pg_advisory_xact_lock(714621, 46)"))
            count = conn.execute(
                text("SELECT COUNT(*) FROM headlines")
            ).scalar_one()
            if count != 0:
                raise RuntimeError(
                    "Evaluation headline table not empty; Modify REFUSED"
                )
            for row in corpus["headlines"]:
                conn.execute(
                    text("""
                        INSERT INTO headlines
                            (text, is_real, source_url, embedding,
                            embedding_model, embedded_at
                        )
                        VALUES
                            (:headline_text, TRUE, :source_url,
                             CAST(:embedding AS vector),
                             :embedding_model, CURRENT_TIMESTAMP
                        )
                    """),
                    {
                        "headline_text": row["text"],
                        "source_url": row["source_url"],
                        "embedding": json.dumps(
                            snapshot["headline_vectors"][row["eval_id"]]
                        ),
                        "embedding_model": snapshot["embedding_model"],
                    },
                )
            loaded = conn.execute(
                text("SELECT COUNT(*) FROM headlines")
            ).scalar_one()
            if loaded != len(corpus["headlines"]):
                raise RuntimeError("Corpus load count mismatch; rolling back")
        print(f"Loaded {loaded} evaluation headlines into {EXPECTED_DB}")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
