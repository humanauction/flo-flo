from __future__ import annotations
from openai import OpenAI
from app.config import settings

# this file is for generating embeddings for text using OpenAI's API.
# Defines a service class that initializes an OpenAI client and provides
# a method to generate embeddings for a given text input.
# Method checks input type to ensures is not empty before making API call.
# Also verifies returned embedding has expected dimension.


class EmbeddingService:
    """OpenAI embedding generation service."""

    def __init__(self) -> None:
        self.client = OpenAI(
            api_key=settings.openai_api_key
        )

    def generate_embedding(
        self,
        text: str,
    ) -> list[float]:
        """
        Generate embedding for supplied text.
        """

        if not isinstance(text, str):
            raise TypeError("text must be a string")

        cleaned = text.strip()

        if not cleaned:
            raise ValueError("text cannot be empty")

        response = self.client.embeddings.create(
            model=settings.embedding_model,
            input=cleaned,
        )

        embedding = response.data[0].embedding

        if len(embedding) != settings.embedding_dim:
            raise RuntimeError(
                f"Unexpected embedding dimension "
                f"{len(embedding)} "
                f"(expected {settings.embedding_dim})"
            )

        return embedding
