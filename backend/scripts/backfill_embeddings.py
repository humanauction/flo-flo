from app.config import settings
from app.db.database import SessionLocal
from app.db.repositories.headline_repository import HeadlineRepository
from app.services.embedding_service import EmbeddingService

# This file is a script to backfill embeddings for headlines that are missing.
# Retrieves headlines without embeddings from the database,
# Generates embeddings using the EmbeddingService,
# Saves them back to the database.


def main() -> None:
    db = SessionLocal()

    try:
        repo = HeadlineRepository(db)
        embedder = EmbeddingService()

        rows = repo.get_headlines_missing_embeddings()

        print(f"Found {len(rows)} headlines needing embeddings")

        for row in rows:
            embedding = embedder.generate_embedding(row.text)

            repo.save_embedding(
                headline_id=row.id,
                embedding=embedding,
                model=settings.embedding_model,
            )

            print(f"Embedded headline {row.id}")

    finally:
        db.close()


if __name__ == "__main__":
    main()
