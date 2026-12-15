from sqlalchemy.orm import Session
from app.db.repositories.headline_repository import HeadlineRepository
from app.services.embedding_service import EmbeddingService
from app.models.headline import Headline
from app.config import settings
from typing import Any, Optional


class HeadlineService:
    """Business logic for headline operations"""

    def __init__(self, db: Session):
        self.repo = HeadlineRepository(db)
        self.embedding_service = EmbeddingService()

    def get_game_headline(self) -> Optional[dict]:
        """Get a random headline for gameplay (hides answer)"""
        headline = self.repo.get_random()
        if not headline:
            return None

        return {
            "id": headline.id,
            "text": headline.text,
            # Don't expose is_real or source_url until user guesses
        }

    def check_guess(self, headline_id: int, guess: bool) -> Optional[dict]:
        """Check if user's guess is correct"""
        headline = self.repo.get_by_id(headline_id)
        if not headline:
            return None

        correct = (guess == bool(headline.is_real))

        return {
            "correct": correct,
            "was_real": headline.is_real,
            "source_url": (
                headline.source_url if bool(headline.is_real) else None
            ),
            "headline_text": headline.text
        }

    def get_stats(self) -> dict:
        """Get database statistics"""
        return {
            "total_headlines": self.repo.count_total(),
            "real_headlines": self.repo.count_real(),
            "fake_headlines": self.repo.count_fake()
        }

    def add_headline(
        self,
        text: str,
        is_real: bool,
        source_url: Optional[str] = None
    ) -> Headline:
        """Add a new headline (from scraper or generator)"""
        if self.repo.exists(text):
            raise ValueError("Headline already exists")

        headline = self.repo.create(
            text=text,
            is_real=is_real,
            source_url=source_url
        )

        try:
            embedding = self.embedding_service.generate_embedding(
                headline.text
                )
            self.repo.save_embedding(
                headline_id=headline.id,
                embedding=embedding,
                model=settings.embedding_model
            )
        except Exception as e:
            # Log the error but don't fail the headline creation
            print(
                f"Error generating embedding for headline "
                f"{headline.id}: {e}"
            )

        return headline

    def get_recent_real_headline_context(
            self,
            limit: int = 3,
    ) -> list[dict[str, Any]]:
        """Get recent real headlines for RAG context"""
        rows = self.repo.get_recent_real(limit=limit)

        return self._headline_context_rows(rows)

    def get_similar_real_headline_context(
        self,
        text: str,
        limit: int = 3,
    ) -> list[dict[str, Any]]:
        """
        Get semantically similar real headlines for RAG context.
        """
        if not isinstance(text, str) or not text.strip():
            return []

        embedding = self.embedding_service.generate_embedding(
            text
        )

        rows = self.repo.get_similar_real_headlines(
            query_embedding=embedding,
            limit=limit,
        )

        return self._headline_context_rows(rows)

    def _headline_context_rows(
        self,
        rows: list[Headline],
    ) -> list[dict[str, Any]]:
        """Convert headline rows into context payloads."""

        context: list[dict[str, Any]] = []

        for row in rows:
            context.append(
                {
                    "headline_id": int(row.id),
                    "text": str(row.text),
                    "source_url": row.source_url,
                    "created_at": row.created_at.isoformat()
                    if getattr(row, "created_at", None) is not None
                    else None,
                    "is_real": bool(row.is_real),
                }
            )

        return context
