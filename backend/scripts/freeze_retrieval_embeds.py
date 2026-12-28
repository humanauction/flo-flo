"""One-time, explicitly billable embedding snapshot creation.

Run from backend/: python scripts/freeze_retrieval_embeds.py
Requires a configured embedding provider/API key. Does not touch PostgreSQL.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from app.config import settings
from app.services.embedding_service import EmbeddingService
from app.services.retrieval_eval_dataset import load_evaluation_dataset

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
CORPUS = FIXTURES / "retrieval_eval_corpus.json"
CASES = FIXTURES / "retrieval_eval_cases.json"
OUTPUT = FIXTURES / "retrieval_eval_embeddings.json"


def fingerprint(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=True).encode()
    ).hexdigest()


def checked_vector(vector: list[float]) -> list[float]:
    if len(vector) != settings.embedding_dim or not all(
        isinstance(
            x, (int, float)
        ) and not isinstance(x, bool) and math.isfinite(x)
        for x in vector
    ) or not any(x != 0 for x in vector):
        raise ValueError("Invalid embedding vector")
    return [float(x) for x in vector]


def main() -> None:
    corpus, cases = load_evaluation_dataset(CORPUS, CASES)
    if OUTPUT.exists():
        raise FileExistsError(f"Snapshot exists; refusing overwrite: {OUTPUT}")
    if (
        settings.embedding_provider != "openai" or not
        settings.openai_api_key.strip()
    ):
        raise RuntimeError(
            "Configure OPENAI_API_KEY and OpenAI embedding provider explicitly"
        )
    embedder = EmbeddingService()
    headline_vectors = {
        row["eval_id"]: checked_vector(
            embedder.generate_embedding(row["text"])
        )
        for row in corpus["headlines"]
    }
    query_vectors = {
        row["query_id"]: checked_vector(
            embedder.generate_embedding(row["query"])
        )
        for row in cases["cases"]
    }
    snapshot = {
        "version": 1,
        "corpus_id": corpus["corpus_id"],
        "corpus_sha256": fingerprint(corpus),
        "cases_sha256": fingerprint(cases),
        "embedding_provider": settings.embedding_provider,
        "embedding_model": settings.embedding_model,
        "embedding_dim": settings.embedding_dim,
        "headline_vectors": headline_vectors,
        "query_vectors": query_vectors,
    }
    # Exclusive creation: never silently replace an established baseline.
    with OUTPUT.open("x", encoding="utf-8") as file:
        json.dump(snapshot, file, indent=2, sort_keys=True)
        file.write("\n")
    print(f"Wrote frozen vectors to {OUTPUT}")


if __name__ == "__main__":
    main()
