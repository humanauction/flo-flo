# flo-flo contributor and agent instructions

## Mission and scope

Flo-Flo ("Florida Man or Fiction") is a learning and portfolio project exploring:

- Retrieval-Augmented Generation (RAG)
- Agent orchestration
- Provenance and auditability
- AI-assisted content generation
- Hybrid human/agent workflows

The goal is not merely to generate headlines. The goal is to build a system that can explain where generation context came from, track generation decisions, and evolve from recency-based prompting to semantic retrieval.

This repository should remain understandable and maintainable by a solo developer returning after long gaps between sessions.

---

## Non-negotiable engineering rules

- Prefer small, testable increments over large refactors.
- Maintain offline testability wherever practical.
- Do not silently replace deterministic behaviour with LLM behaviour.
- Preserve provenance whenever generation behaviour changes.
- Keep OpenAI-dependent tests isolated behind explicit markers.
- Keep scraping, generation, retrieval, persistence, and API concerns separated.
- Do not break admin audit visibility for convenience.
- Do not commit secrets, API keys, local database files, caches, embeddings generated from private content, or environment-specific files.

---

## Retrieval-Augmented Generation principles

Current architecture intentionally progresses through:

```text
Manual Context
    ↓
Recent Headline Context
    ↓
Semantic Retrieval
```

Avoid introducing complexity that bypasses this progression.

All retrieval implementations should:

be explainable
be testable
produce auditable context
support provenance reporting
be maintainable

## Validation baseline

Before merging significant changes:

```code
task ts-bk
task ts-ag
```

Expected:

```output
Backend tests passing
Agent tests passing
```

When frontend behaviour changes:

```code
task ts-fr
```

When OpenAI behaviour changes:

```code
task ts-openai
```

When retrieval behaviour changes:

```code
task rag-backfill
```

and verify embeddings are persisted correctly.

## Required session handover

Before ending a material session, follow:

docs/session-handover.md

The next contributor should be able to continue without relying on chat history.

## Current known constraints

Generation currently relies primarily on recency-based context selection.
Vector retrieval implementation is in progress.
PostgreSQL and pgvector are operational.
Embedding service exists but retrieval is not yet complete.
Budget tracking exists; active enforcement is not yet implemented.
Offline tests are the default reliability gate.
