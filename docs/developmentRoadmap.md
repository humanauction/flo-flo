# Flo-Flo development roadmap

## Product direction

Build an explainable agent-assisted game that explores provenance-aware Retrieval-Augmented Generation.

The long-term objective is trustworthy generation supported by:

- retrieval
- provenance
- auditability
- reproducibility

---

## Phase 1 — foundation ✅

Completed.

- FastAPI backend
- Next.js frontend
- headline storage
- gameplay loop

---

## Phase 2 — agents ✅

Completed.

- scraper agent
- generator agent
- orchestration
- database tooling

---

## Phase 3 — provenance and administration ✅

Completed.

- generation audits
- provenance tracking
- admin jobs
- context injection
- context ranking
- source diversity

---

## Phase 4 — RAG-V1 🚧

Priority: P0

Goal: Replace recency-driven context selection with semantic retrieval.

## Phase 4: RAG-V1 (Current)

Goal: replace recency-based context selection with semantic retrieval.

### 4.1 Infrastructure ✅

[x] PostgreSQL
[x] pgvector
[x] embedding schema
[x] embedding configuration

### 4.2 Embeddings ✅

[x] embedding service
[x] embed-on-create workflow
[x] embedding persistence
[x] embedding status verification

#### Notes

- PostgreSQL 18 operational.
- pgvector installed and active.
- OpenAI text-embedding-3-small generating 1536-dimension vectors.
- Headlines automatically receive embeddings on creation.
- Current database state verified:

| state      | result |
| ---------- | ------ |
| headlines  | 23     |
| embeddings | 23     |
| coverage   | 100%   |

### 4.3 Retrieval 🚧

[x] vector similarity search
[x] repository retrieval methods
[ ] top-k retrieval selection
[ ] retrieval tests

### 4.4 Retrieval Quality 🚧

[ ] source diversity filtering
[ ] duplicate suppression
[ ] retrieval diagnostics
[ ] similarity threshold tuning

### 4.5 Generator Integration 🚧

[ ] retrieval-driven context selection
[ ] provenance enrichment
[ ] retrieval effectiveness validation
[ ] coexistence testing with current recency strategy

### 4.6 Operational Controls 🚧

[ ] budget enforcement
[ ] admin diagnostics
[ ] retrieval metrics

## Phase 5 — product improvements

Priority: P1

- user accounts
- stats
- leaderboards
- social sharing
- mobile polish

---

## Explicitly deferred

- multi-provider RAG
- local vector stores
- self-hosted embedding models
- multi-agent retrieval pipelines
- model fine tuning

`Wont-have` until RAG-V1 is complete.

---

## Recommended next implementation slice

Complete Phase 4.3 retrieval:

[-] Add repository vector-search method
[-] Verify cosine-distance ranking
[-] Add retrieval tests
[-] Return top-k most similar real headlines

Acceptance: Given a headline, the system retrieves semantically related real headlines using pgvector similarity search.

Then: Phase 4.5 generator integration.
