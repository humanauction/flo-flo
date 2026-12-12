from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional, List
from app.models.headline import Headline
from datetime import datetime, timezone


class HeadlineRepository:
    """Database operations for headlines"""

    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        text: str,
        is_real: bool,
        source_url: Optional[str] = None
    ) -> Headline:
        """Create a new headline"""
        headline = Headline(
            text=text,
            is_real=is_real,
            source_url=source_url
        )
        self.db.add(headline)
        self.db.commit()
        self.db.refresh(headline)

        return headline

    def get_by_id(self, headline_id: int) -> Optional[Headline]:
        """Get headline by ID"""
        return (
            self.db.query(Headline)
            .filter(Headline.id == headline_id)
            .first()
        )

    def get_random(self) -> Optional[Headline]:
        """Get a random headline for the game"""
        return self.db.query(Headline).order_by(func.random()).first()

    def get_all(self, skip: int = 0, limit: int = 100) -> List[Headline]:
        """Get all headlines with pagination"""
        return self.db.query(Headline).offset(skip).limit(limit).all()

    def count_total(self) -> int:
        """Count total headlines"""
        return self.db.query(Headline).count()

    def count_real(self) -> int:
        """Count real headlines"""
        return (
            self.db.query(Headline)
            .filter(Headline.is_real.is_(True))
            .count()
        )

    def count_fake(self) -> int:
        """Count fake headlines"""
        return (
            self.db.query(Headline)
            .filter(Headline.is_real.is_(False))
            .count()
        )

    def exists(self, text: str) -> bool:
        """Check if headline already exists"""
        exists = (
            self.db.query(Headline)
            .filter(Headline.text == text)
            .first()
        )
        return exists is not None

    def delete(self, headline_id: int) -> bool:
        """Delete a headline by ID"""
        headline = self.get_by_id(headline_id)
        if headline:
            self.db.delete(headline)
            self.db.commit()
            return True
        return False

    def get_recent_real(self, limit: int = 3) -> List[Headline]:
        """Get recent real headlines for RAG context"""
        safe_limit = max(1, min(limit, 10))
        return (
            self.db.query(Headline)
            .filter(Headline.is_real.is_(True))
            .order_by(Headline.created_at.desc(), Headline.id.desc())
            .limit(safe_limit)
            .all()
        )

    def get_headlines_missing_embeddings(
        self,
        limit: int = 100,
    ) -> list[Headline]:
        return (
            self.db.query(Headline)
            .filter(
                Headline.embedding.is_(None)
            )
            .limit(limit)
            .all()
        )

    def count_missing_embeddings(self) -> int:
        return (
            self.db.query(Headline)
            .filter(Headline.embedding.is_(None))
            .count()
        )

    def save_embedding(
        self,
        headline_id: int,
        embedding: list[float],
        model: str,
    ) -> None:

        row = self.get_by_id(headline_id)

        if row is None:
            raise ValueError(
                f"Headline {headline_id} not found"
            )

        row.embedding = embedding
        row.embedding_model = model
        row.embedded_at = datetime.now(
            timezone.utc
        )

        self.db.commit()

    def get_similar_real_headlines(
        self,
        query_embedding: list[float],
        limit: int = 8,
    ) -> list[Headline]:
        """Get semantically similar real headlines."""

        safe_limit = max(1, min(limit, 20))

        return (
            self.db.query(Headline)
            .filter(
                Headline.is_real.is_(True),
                Headline.embedding.is_not(None),
            )
            .order_by(
                Headline.embedding.cosine_distance(
                    query_embedding
                )
            )
            .limit(safe_limit)
            .all()
        )
