# Flo-Flo development roadmap

## Product direction

Build an explainable agent-assisted game that explores provenance-aware Retrieval-Augmented Generation.

The long-term objective is not headline generation.

The objective is trustworthy generation supported by:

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

Goal:

Replace recency-driven context selection with semantic retrieval.

### 4.1 Infrastructure ✅

- PostgreSQL migration
- pgvector installation
- embedding schema
- embedding configuration
- embedding service

Acceptance:

- embeddings can be generated
- embeddings can be stored

---

### 4.2 Embedding lifecycle 🚧

- embed-on-create workflow
- embedding backfill tooling
- embedding status reporting

Acceptance:

New headlines automatically receive embeddings.

---

### 4.3 Retrieval 🚧

- cosine similarity search
- top-k retrieval
- retrieval repository methods

Acceptance:

Relevant headlines retrieved from vector search.

---

### 4.4 Retrieval quality 🚧

- diversity filtering
- duplicate suppression
- retrieval diagnostics

Acceptance:

Retrieval context remains varied and useful.

---

### 4.5 Operational controls 🚧

- budget enforcement
- retrieval metrics
- admin diagnostics

Acceptance:

Usage and spend become observable and controllable.

---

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

These remain future considerations until RAG-V1 is complete.

---

## Recommended next implementation slice

Complete Phase 4.2:

1. Embed-on-create
2. Embedding backfill tooling
3. Embedding status reporting

Then:

Phase 4.3 vector retrieval.
