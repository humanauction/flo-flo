
# This script is a smoke test for the headline retrieval functionality.

from app.db.database import SessionLocal
from app.db.repositories.headline_repository import HeadlineRepository
from app.services.embedding_service import EmbeddingService


def main() -> None:
    db = SessionLocal()

    try:
        repo = HeadlineRepository(db)
        embedder = EmbeddingService()

        embedding = embedder.generate_embedding(
            "Florida man steals neighbour's inflatable flamingo"
        )

        results = repo.get_similar_real_headlines(
            query_embedding=embedding,
            limit=5,
        )

        print(f"Retrieved {len(results)} results\n")

        for row in results:
            print(
                f"id={row.id} "
                f"is_real={row.is_real} "
                f"text={row.text[:80]}"
            )

    finally:
        db.close()


if __name__ == "__main__":
    main()
