# Flo-Flo: Current Development Handover

## Updated

Following the first successful Phase 4.6 pgvector retrieval baseline. Exact session timestamp not recorded.

## Owner/session

HA / Flo-Flo PostgreSQL RAG, generator integration, provenance, evaluation and CI.

## Objective

Establish a reproducible retrieval-quality baseline for the PostgreSQL/pgvector RAG workflow, keeping routine tests offline and test/evaluation databases separate from the application database.

## Status

- **Phase 4.3: complete and tested.** PostgreSQL/pgvector retrieval, 1536-dimensional embeddings, cosine-distance ranking and real-only filtering.
- **Phase 4.4: complete and tested.** Recency and relevance selectors, deduplication and source diversity; five relevance-selector tests passed.
- **Phase 4.5: offline integration complete.** Optional topic-driven semantic retrieval, recency fallback and provenance metadata. Six generator orchestration/provenance integration tests passed. Live OpenAI generation with semantic context has not been verified.
- **Phase 4.6: engineering baseline captured.** Fixed pilot corpus, frozen embeddings, isolated evaluation DB, guarded loader and read-only pgvector runner all worked. Mean Precision@8 = 0.15, Recall@8 = 1.0, MRR@8 = 1.0 over five queries and four headlines. Relevance labels remain provisional.
- **Offline CI:** user reported fixed and green; OpenAI-marked tests excluded from routine runs.

## Completed: PostgreSQL retrieval and generator

- `HeadlineRepository.get_similar_real_headlines(query_embedding, limit)` returns `list[Headline]`, filters to real embedded headlines, ranks by cosine distance and caps the limit at 20.
- `HeadlineService.get_similar_real_headline_context(text, limit)` embeds a query and converts retrieved rows into context payloads.
- `_select_deterministic_context()` selects recency context; `_select_relevance_context()` preserves candidate similarity order subject to source-diversity selection and duplicate filtering.
- `generate_fake_headlines(count=5, topic=None)` retains count-only compatibility.
- `settings.rag_enabled=False`, `rag_top_k=8`, `rag_max_context_rows=3`; semantic retrieval runs when enabled with a nonblank topic, otherwise recency is used.
- `_get_generation_context()` returns `context`, `retrieval_strategy`, `retrieval_query`, `retrieval_fallback_reason`.
- Fallback reasons: `rag_disabled`, `topic_not_provided`, `semantic_no_results`, `semantic_error`; successful semantic retrieval records `None`.
- Existing provenance fields, including `recent_real_context`, remain; retrieval metadata was added under `PROVENANCE_SCHEMA_VERSION = 1`. Strict downstream schema consumers still need checking.
- Provider fallback (OpenAI to templates) is distinct from retrieval fallback.

### Phase 4.5 offline integration tests passed

- `test_provenance_semantic_success`
- `test_provenance_semantic_no_results`
- `test_provenance_semantic_error`
- `test_provenance_rag_disabled`
- `test_provenance_topic_not_provided`
- `test_provenance_preserves_existing_context`

These exercise the generator orchestration through mocked retrieval, provider and persistence boundaries. They do not demonstrate a live OpenAI end-to-end run.

## Test and CI history

- Historical PostgreSQL-backed results: repository 5 passed, headline service 6 passed, routers 19 passed; 30 across distinct suites, not a complete-suite count.
- Frontend Jest last reported: 2 suites, 8 tests passed, 63.09% line coverage.
- Offline retrieval metric tests: 13 passed in isolated execution; user later confirmed local tests green.
- Evaluation dataset validator tests: 18 passed in isolated execution; user confirmed local tests green.
- Corpus loader offline safety tests: user confirmed green.
- Agents CI import failure (`ModuleNotFoundError: app`) was resolved by installing the sibling backend package in the agents job; keep package installation rather than depending only on `PYTHONPATH`.
- User added a Taskfile command for process-scoped `TEST_DATABASE_URL` when running database-backed tests.
- Manual integration workflow supports `external`, `openai` and `all`; no live integration success is claimed.

## Phase 4.6: fixed evaluation corpus and baseline

### Versioned data and tooling

- `backend/tests/fixtures/retrieval_eval_corpus.json`: four source-backed, paraphrased real-headline records with stable `eval_id` values.
- `backend/tests/fixtures/retrieval_eval_cases.json`: five queries and provisional editorial relevance labels.
- `backend/tests/fixtures/retrieval_eval_embeddings.json`: frozen 1536-dimensional vectors, model `text-embedding-3-small`; **do not overwrite or regenerate** for this baseline.
- `backend/app/services/retrieval_eval_dataset.py`: validates version, corpus IDs, source URLs, unique IDs and relevance references.
- `backend/app/services/retrieval_evaluation.py`: pure Precision@k, Recall@k, reciprocal-rank and macro aggregation metrics.
- `backend/scripts/freeze_retrieval_embeddings.py`: one-time, potentially billable embedding snapshot generator.
- `backend/scripts/load_retrieval_eval_corpus.py`: guarded loader restricted to `floridaman_eval`, validates snapshot, refuses nonempty headline tables, inserts in a transaction.
- `backend/scripts/evaluate_retrieval.py`: read-only pgvector runner, verifies database identity and frozen embeddings, prints metrics JSON.
- **Baseline artifact:** `backend/tests/fixtures/retrieval_eval_baseline_v1.json` (supplied with this handover).

### Verified database provisioning

- Local `psql` client: PostgreSQL **18.7 (Homebrew)**; server accepted connections on localhost:5432.
- Database `floridaman_eval` created and connected as `guns4kids`.
- pgvector extension installed: **0.8.7**.
- Alembic migrations applied successfully: `18a6bfb4fa39` initial schema, `9f2b4a7d1c0e` generation audits, `af06c5742fe2` RAG embeddings; `af06c5742fe2 (head)` confirmed.
- Tables present: `alembic_version`, `generation_audits`, `headlines`, `token_usage`.
- Headline count before loading: 0.
- Guarded loader reported `Loaded 4 evaluation headlines into floridaman_eval`.
- Post-load: four real records, IDs 1–4, embedding model `text-embedding-3-small`, and all four embeddings non-null.

### First retrieval baseline: reported results

- Corpus ID: `flo-flo-pilot-v1`
- Corpus SHA-256: `949bd5ea9b7b68b75d5a7f061c51c2f17a153fc2471f479f14e46d1b78434e8e`
- Cases SHA-256: `9bc81e09d9105741535f8b47bbc4f737ef0c27b4dfe892d3c2d1462af3495670`
- Embedding model: `text-embedding-3-small`; dimension: 1536.
- k = 8; 4 headlines; 5 queries.
- q001–q004: Precision@8 = 0.125, Recall@8 = 1.0, reciprocal rank = 1.0 each.
- q005: Precision@8 = 0.25, Recall@8 = 1.0, reciprocal rank = 1.0.
- Macro averages: **Precision@8 = 0.15; Recall@8 = 1.0; MRR@8 = 1.0**.

**Interpretation:** All labelled relevant items were retrieved within the first eight, and the first relevant result was ranked first for each query. Because there are only four headlines and k=8, Precision@8 is constrained by corpus size. This is a successful _engineering baseline_, not a validated estimate of real-world retrieval quality. Labels are provisional and the sample is very small. The runner evaluates direct pgvector SQL rather than calling `HeadlineRepository.get_similar_real_headlines()`.

## Database safeguards and outstanding audit

- `backend/tests/conftest.py` requires explicit `TEST_DATABASE_URL`, validates PostgreSQL and `floridaman_test`, checks the live `current_database()` before `create_all()` or table deletion, and does not automatically `drop_all()`.
- Backend `db_session` fixture still deletes all registered table rows before each test. Avoid parallel execution or using that fixture against evaluation/production databases.
- FastAPI test client overrides `get_db` and patches admin `_DB_SESSION_FACTORY`; agent tool tests separately patch `db_tools.SessionLocal` and mock embeddings.
- Audit other direct `SessionLocal`/background entry points and consider a dedicated restricted test role.
- The evaluation runner requests read-only transactions and checks `floridaman_eval`, but a database-level read-only role remains recommended.
- `create_all()` is not a migration-history test; evaluation DB migration history was separately verified with Alembic.
- Never log credential-bearing DSNs or use production records as fixtures.

## Verification commands

From `backend/`, using an explicit evaluation-only connection string:

```bash
EVAL_DATABASE_URL="postgresql://guns4kids@localhost:5432/floridaman_eval" \
python scripts/evaluate_retrieval.py
```

The loader is intentionally **not idempotent** and refuses a nonempty corpus table. Do not rerun it after the successful load or regenerate the frozen embeddings.

Offline tests:

```bash
python -m pytest tests/test_services/test_retrieval_evaluation.py -vv
python -m pytest tests/test_services/test_retrieval_eval_dataset.py -vv
python -m pytest tests/test_services/test_load_retrieval_eval_corpus.py -vv
```

Agent generator checks from project root:

```bash
python -m pytest agents/tests/test_generator_agent.py -m "not external and not openai" -vv
```

## Confirmed relevant files

- `backend/app/config.py`
- `backend/app/db/database.py`
- `backend/app/db/repositories/headline_repository.py`
- `backend/app/services/headline_service.py`
- `backend/app/services/embedding_service.py`
- `backend/app/services/retrieval_evaluation.py`
- `backend/app/services/retrieval_eval_dataset.py`
- `backend/tests/conftest.py`
- `backend/tests/test_services/test_headline_service.py`
- `backend/scripts/smoke_retrieve.py`
- `backend/scripts/freeze_retrieval_embeddings.py`
- `backend/scripts/load_retrieval_eval_corpus.py`
- `backend/scripts/evaluate_retrieval.py`
- `backend/tests/fixtures/retrieval_eval_corpus.json`
- `backend/tests/fixtures/retrieval_eval_cases.json`
- `backend/tests/fixtures/retrieval_eval_embeddings.json`
- `backend/tests/fixtures/retrieval_eval_baseline_v1.json`
- `agents/src/agents/generator_agent.py`
- `agents/tests/test_generator_agent.py`
- `docs/developmentRoadmap.md`
- `docs/handover/current.md`
- `Taskfile.yml`

## Next deliverable: Phase 4.7 retrieval quality benchmarking

1. Commit the frozen embedding snapshot and the baseline report without regenerating them. Confirm repository size and any data/licensing considerations.
2. Review and approve or revise the provisional relevance labels; changes require a new version/fingerprint and new baseline, not silent edits to v1.
3. Expand the corpus beyond eight real headlines with stable evaluation IDs and verified sources.
4. Add smaller cutoffs such as Precision@3, Recall@3 and MRR@3 to match generator context capacity, while retaining the v1 @8 report unchanged.
5. Compare direct pgvector ranking against the actual `HeadlineRepository` method using the same frozen vectors and corpus.
6. Reconcile `docs/developmentRoadmap.md` and audit strict provenance-schema consumers.
7. Separately complete database-role/isolation review and a deliberate, budgeted live OpenAI semantic-generation smoke test.

**TLDR:** Phase 4.6 produced successful, reproducible pilot engineering baseline. Perfect pilot Recall@8/MRR@8 vs. production retrieval quality, so next steps to be: human label review, corpus expansion, application-level benchmarking.
