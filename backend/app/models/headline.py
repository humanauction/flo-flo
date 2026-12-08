from __future__ import annotations
import datetime
from typing import Optional
from sqlalchemy import String, DateTime, func, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.db.database import Base
from pgvector.sqlalchemy import Vector
from app.config import settings


class Headline(Base):
    __tablename__ = "headlines"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    text: Mapped[str] = mapped_column(
        Text,
        unique=True
    )

    is_real: Mapped[bool] = mapped_column()

    source_url: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True
    )

    scraped_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    embedding: Mapped[Optional[list[float]]] = mapped_column(
        Vector(settings.embedding_dim),
        nullable=True
    )

    embedding_model: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True
    )

    embedded_at: Mapped[Optional[datetime.datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    def __repr__(self):
        return (
            f"<Headline(id={self.id}, text='{self.text[:30]}...', "
            f"is_real={self.is_real})>"
        )
