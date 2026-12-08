from unittest.mock import Mock

from app.services.embedding_service import EmbeddingService

# this file is for testing the EmbeddingService class. tests ensure service
# correctly handles: input validation, API calls, embedding dimension checks.


def test_embedding_dimension_validation():
    service = EmbeddingService()

    service.client = Mock()

    service.client.embeddings.create.return_value = Mock(
        data=[
            Mock(
                embedding=[0.1] * 1536
            )
        ]
    )

    result = service.generate_embedding(
        "Florida man steals flamingo"
    )

    assert len(result) == 1536
