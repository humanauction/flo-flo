"""Read-only pgvector evaluation against an isolated, pre-seeded corpus.

Run from backend/: EVAL_DATABASE_URL=... python scripts/evaluate_retrieval.py
No OpenAI calls and no INSERT/UPDATE/DELETE/DDL.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.services.retrieval_eval_dataset import load_evaluation_dataset
from app.services.retrieval_eval_cutoffs import evaluate_cutoffs

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
EXPECTED_DB = "floridaman_eval"


def fingerprint(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=True).encode()
    ).hexdigest()


def _check_vectors(vectors: object, ids: set[str], dim: int) -> None:
    if not isinstance(vectors, dict) or set(vectors) != ids:
        raise ValueError(
            "Frozen embedding IDs do not match the evaluation corpus"
        )
    for vector in vectors.values():
        if not isinstance(vector, list) or len(vector) != dim:
            raise ValueError("Frozen embedding dimension mismatch")
        if not all(
            type(v) in (float, int) and math.isfinite(v) for v in vector
        ):
            raise ValueError("Invalid frozen embedding value")
        if not any(v != 0 for v in vector):
            raise ValueError("Zero embedding vector is invalid")


def main() -> None:
    corpus, cases = load_evaluation_dataset(
        FIXTURES / "retrieval_eval_corpus.json",
        FIXTURES / "retrieval_eval_cases.json",
    )
    frozen = json.loads((
        FIXTURES / "retrieval_eval_embeddings.json"
    ).read_text(encoding="utf-8"))

    if (
        frozen.get("version") != 1 or
        frozen.get("corpus_id") != corpus["corpus_id"]
    ):
        raise ValueError("Frozen snapshot version/corpus mismatch")
    if (
        frozen.get("corpus_sha256") != fingerprint(corpus) or
        frozen.get("cases_sha256") != fingerprint(cases)
    ):
        raise ValueError("Corpus/cases changed after embeddings were frozen")
    dim = frozen.get("embedding_dim")
    if type(dim) is not int or dim != 1536:
        raise ValueError("Expected 1536-dimensional embeddings")
    _check_vectors(
        frozen.get("headline_vectors"),
        {r["eval_id"] for r in corpus["headlines"]},
        dim
    )
    _check_vectors(
        frozen.get("query_vectors"),
        {r["query_id"] for r in cases["cases"]},
        dim
    )

    dsn = os.getenv("EVAL_DATABASE_URL")
    if not dsn:
        raise RuntimeError("EVAL_DATABASE_URL must be configured")
    url = make_url(dsn)
    if url.get_backend_name() != "postgresql" or url.database != EXPECTED_DB:
        raise RuntimeError(
            "Evaluation requires isolated floridaman_eval PostgreSQL database"
        )
    # Connect using a read-only role; the transaction also rejects writes.
    engine = create_engine(
        dsn, connect_args={"options": "-c default_transaction_read_only=on"}
    )
    try:
        with engine.connect() as conn:
            actual = conn.execute(
                text("SELECT current_database()")
            ).scalar_one()
            if actual != EXPECTED_DB:
                raise RuntimeError("Connected to an unexpected database")
            # Require exact corpus content and embeddings.
            # IDs may differ across imports.
            rows = conn.execute(text("""
                SELECT id, text, source_url, embedding_model,
                       embedding::text AS embedding_text
                FROM headlines
                WHERE is_real IS TRUE AND embedding IS NOT NULL
            """)).mappings().all()
            if len(rows) != len(corpus["headlines"]):
                raise RuntimeError(
                    "Evaluation DB does not contain exactly the fixed corpus"
                )
            db_ids: dict[str, int] = {}
            for item in corpus["headlines"]:
                matches = [r for r in rows if r["text"] == item["text"]
                           and r["source_url"] == item["source_url"]]

                if len(matches) != 1:
                    raise RuntimeError(
                        f"Missing or duplicate evaluation headline: {
                            item['eval_id']
                        }"
                    )
                row = matches[0]
                if row["embedding_model"] != frozen["embedding_model"]:
                    raise RuntimeError("Stored embedding model mismatch")
                stored = json.loads(row["embedding_text"])
                expected = frozen["headline_vectors"][item["eval_id"]]
                if len(stored) != dim or any(abs(a - b) > 1e-6 for a, b in zip(
                    stored, expected
                )):
                    raise RuntimeError(
                        "Stored embedding differs from frozen snapshot"
                    )
                db_ids[item["eval_id"]] = row["id"]

            k = 8
            evaluated = []
            for case in cases["cases"]:
                vector = frozen["query_vectors"][case["query_id"]]
                # Explicitly scoped to verified corpus;
                # cosine distance via pgvector.
                ranked = conn.execute(text("""
                    SELECT id FROM headlines
                    WHERE id = ANY(:allowed_ids)
                    ORDER BY embedding <=> CAST(:query_vector AS vector), id
                    LIMIT :k
                """), {
                    "allowed_ids": list(db_ids.values()),
                    "query_vector": json.dumps(vector),
                    "k": k,
                }).scalars().all()
                evaluated.append({
                    "query_id": case["query_id"],
                    "retrieved_ids": ranked,
                    "relevant_headline_ids": [db_ids[i] for i in case[
                        "relevant_eval_ids"
                    ]],
                })
            report = evaluate_cutoffs(
                evaluated,
                cutoffs=(3, 8),
            )
            report["corpus_id"] = corpus["corpus_id"]
            report["embedding_model"] = frozen["embedding_model"]
            report["embedding_dim"] = dim
            report["corpus_sha256"] = frozen["corpus_sha256"]
            report["cases_sha256"] = frozen["cases_sha256"]
            print(json.dumps(report, indent=2, sort_keys=True))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
