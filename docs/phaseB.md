# Phase B expanded

## 5.1 tail

Step 5: Run migrations

Verify current state:

```python
cd backend

python -m alembic current
```

Then:

python -m alembic upgrade head

Expected:

18a6bfb4fa39
9f2b4a7d1c0e
af06c5742fe2

to be applied.

Step 6: Verify schema

Inside Postgres:

```sql
\d headlines
```

You should see:

```output
text
source_url
scraped_at
created_at

embedding
embedding_model
embedded_at


embedding vector(1536)
```

Checkpoint

[ ] Data storage working
[ ] Vectors storable

No embedding generation yet, only storage.

### Phase B.2 - Embedding Service

Architectural goal

Introduce:

```python
EmbeddingProvider
```

to later swap out OpenAI for local embeddings, without changing retrieval code:

```workflow
OpenAI
↓
Local embeddings
```

Proposed structure

New file: `backend/app/services/embedding_service.py`

Interface

```python
from typing import Protocol

class EmbeddingProvider(Protocol):
def embed(self, text: str) -> list...
```

OpenAI implementation

pseudo but using: `text-embedding-3-small` to matches ADR:

```python
class OpenAIEmbeddingProvider:
def embed(self, text: str) -> list...
```

Service wrapper

```python
class EmbeddingService:
def **init**(self, provider):
self.provider = provider

    def embed_text(self, text: str) -> list
    return self.provider.embed(text)
```

No factory pattern yet.

Phase B.3 - Repository support

Add methods to:

`headline_repository.py`

Missing embeddings

```python
def get_headlines_missing_embeddings(...)
```

Purpose:

backfill
Save embedding
def update_embedding(...)

Purpose: persist vectors

### Phase B.4 - Backfill Command

Goal: Generate embeddings for all existing real headlines.

New script:

`backend/scripts/backfill_embeddings.py`

```Workflow

Select headlines
↓
Missing embedding?
↓
Generate embedding
↓
Save embedding
↓
Mark embedded_at
```

### Phase B.5 - Retrieval

Only after embeddings exist.

Add repository method:

```python
get_similar_real_headlines()
```

Pseudo, but using pgvector:

```workflow
query_vector
↓
cosine distance
↓
top_k
```

### Phase B.6 - Replace Current Context

Current:

```python
get_recent_real_headline_context()
```

retrieves:

`latest headlines`

Replace with:

```python
get_retrieved_headline_context()
```

which does:

```workflow
generate query embedding
↓
vector search
↓
similar headlines
↓
context
```
