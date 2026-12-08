from app.services.embedding_service import (
    EmbeddingService
)

service = EmbeddingService()

embedding = service.generate_embedding(
    "Florida man rides alligator through car wash"
)

print(len(embedding))
