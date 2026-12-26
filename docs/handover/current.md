# Flo-Flo: Current Development Handover

## Updated

Following completion of Phase 4.5 offline integration tests and preparation of Phase 4.6 retrieval evaluation. Exact timestamp not recorded.

## Owner/session

HA / Flo-Flo PostgreSQL RAG, generator integration, provenance and retrieval evaluation.

## Objective

Build verifiable PostgreSQL/pgvector retrieval and generator context selection, then establish a repeatable retrieval-quality baseline without routine OpenAI calls.

## Status

- **Phase 4.3: complete and tested.** PostgreSQL/pgvector retrieval, 1536-dimensional embeddings, cosine-distance ranking and real-only filtering.
- **Phase 4.4: complete and tested.** Relevance selector, duplicate filtering and source diversity; five selector tests passed.
- **Phase 4.5: offline integration complete.** Optional topic-driven semantic retrieval, recency fallback, provenance strategy/query/fallback metadata; all six new generator orchestration/provenance tests reported green. Live OpenAI semantic generation not yet verified.
- **Phase 4.6: Step 1 supplied.** Pure offline metrics module and tests; 13 tests passed in an isolated check, not yet confirmed in the user's repository.
- OpenAI-marked tests remain excluded from routine offline CI. No new application schema migration required for these milestones.

## Completed: PostgreSQL retrieval

- `HeadlineRepository.get_similar_real_headlines(query_embedding, limit)` returns `list[Headline]`, filters to real headlines with embeddings, ranks by pgvector cosine distance and caps the limit at 20.
- `HeadlineService.get_similar_real_headline_context(text, limit)` embeds the query and produces context payloads.
- Agent database tools expose recent-real and semantic context retrieval.
- Historical PostgreSQL-backed results: repository 5 passed, headline service 6 passed, router tests 19 passed (30 across distinct suites; not a full-suite count).
- Earlier embedding/retrieval smoke tests succeeded.

## Completed: retrieval selection and generator

- `_select_deterministic_context()` remains the recency selector.
- `_select_relevance_context()` accepts similarity-ranked candidates, filters invalid/duplicate text, prioritises source diversity and fills remaining capacity in input order. Source diversity can change strict score order.
- `generate_fake_headlines(count=5, topic=None)` retains count-only compatibility.
- `settings.rag_enabled=False`, `rag_top_k=8`, `rag_max_context_rows=3`; semantic retrieval runs only when enabled and a non-empty topic is supplied.
- Missing topic, disabled RAG, semantic errors or empty semantic results use recency context.
- `_get_generation_context()` returns typed `context`, `retrieval_strategy`, `retrieval_query`, `retrieval_fallback_reason`.
- Fallback reasons: `rag_disabled`, `topic_not_provided`, `semantic_no_results`, `semantic_error`; successful semantic retrieval uses `None`.
- Provenance retains `recent_real_context` and its count, adds retrieval metadata, and remains `PROVENANCE_SCHEMA_VERSION = 1` pending strict-consumer compatibility audit.
- Headline-generation provider fallback (OpenAI to templates) is separate from retrieval fallback.
- The OpenAI prompt's description of context was recommended for wording cleanup; application of that cosmetic edit is not verified.

### Offline Phase 4.5 tests reported passing

- `test_provenance_semantic_success`
- `test_provenance_semantic_no_results`
- `test_provenance_semantic_error`
- `test_provenance_rag_disabled`
- `test_provenance_topic_not_provided`
- `test_provenance_preserves_existing_context`

These test the generator tool through mocked provider, retrieval and persistence boundaries. They do not establish live OpenAI or PostgreSQL end-to-end quality.

## CI and test setup

- User reports all current offline tests green; added a Taskfile command for repeatable test DB environment setup.
- `TEST_DATABASE_URL` is intentionally required explicitly; do not fall back to the application `DATABASE_URL` or persist it unnecessarily in shell profiles.
- Frontend Jest last reported: 2 suites, 8 tests passed, 63.09% line coverage.
- Manual integration workflow offers `external`, `openai` and `all` selections; no live integration success is claimed.

## Database safeguards: verified from supplied source

- Current `backend/tests/conftest.py` requires `TEST_DATABASE_URL`, validates PostgreSQL and configured database `floridaman_test`, compares against production URL, and checks live `SELECT current_database()` before `create_all()` or table deletion.
- Backend `db_engine` fixture uses `create_all()` but no automatic `drop_all()`; `db_session` clears all registered tables before each test and commits.
- Backend `client` fixture overrides FastAPI `get_db` and patches admin `_DB_SESSION_FACTORY` to a test-specific sessionmaker.
- Supplied agent-tool fixture separately validates test DB identity, patches `db_tools.SessionLocal`, mocks embedding generation and clears registered test tables.
- These guards were inspected from user-supplied code; a complete audit of all direct production-engine/session imports and background paths is still outstanding.

### Remaining database safety work

- Check direct `SessionLocal`, admin/background sessions and any other entry points for bypasses.
- Test-wide deletion is destructive within `floridaman_test` and unsafe for parallel tests or pre-existing test data; assess isolation strategy against cross-session admin tests before changing it.
- Prefer a dedicated test PostgreSQL role with no production privileges.
- Verify fresh DB creation through Alembic migrations and pgvector extension setup; `create_all()` does not validate migrations.
- Avoid printing password-bearing DSNs or using production data.
- Earlier pytest-asyncio loop-scope warning is non-blocking; latest status unknown.

## Phase 4.6: repeatable retrieval-quality evaluation

### Step 1: pure offline metrics (new files supplied)

- `backend/app/services/retrieval_evaluation.py`: Precision@k, Recall@k, reciprocal rank truncated at k, and macro-averaged dataset summary.
- `backend/tests/test_services/test_retrieval_evaluation.py`: synthetic arithmetic and input-validation tests; **13 passed in an isolated Python/pytest check**, with one unrelated pytest plugin deprecation warning. These are _not_ measured RAG quality scores.
- The module rejects empty relevance labels for recall, duplicate IDs, invalid k and duplicate query IDs. It requires at least one evaluation case.
- Neither file needs PostgreSQL or OpenAI, nor a new fixtures directory.

### Step 2: fixed labelled corpus (not yet implemented)

- Create `backend/tests/fixtures/retrieval_eval_cases.json` only once actual fixed records, stable headline IDs and manually labelled relevant matches exist.
- Do not invent evaluation labels or use live development database IDs as permanent ground truth without a controlled snapshot.
- Use fixed, versioned query embeddings for offline comparison, consistent with the stored headline embedding model and dimension.

### Step 3: read-only runner (not yet implemented)

- Proposed `backend/scripts/evaluate_retrieval.py` should use the existing `HeadlineRepository.get_similar_real_headlines(query_embedding, limit)` and its `Headline` return objects.
- Verify the target database identity and fixed corpus before evaluation; never mutate the database.
- Record corpus version, embedding model/dimension, k, query IDs, retrieved IDs and per-query/aggregate metrics in a JSON report.
- `backend/scripts/smoke_retrieve.py` is the existing script convention to consult before writing the runner.

## Confirmed relevant paths

- `backend/app/config.py`
- `backend/app/db/database.py`
- `backend/app/db/repositories/headline_repository.py`
- `backend/app/services/headline_service.py`
- `backend/app/services/embedding_service.py`
- `backend/tests/conftest.py`
- `backend/tests/test_services/test_headline_service.py`
- `backend/scripts/smoke_retrieve.py`
- `agents/src/agents/generator_agent.py`
- `agents/src/agents/tools/database.py`
- `agents/tests/test_generator_agent.py`
- `agents/tests/test_tools/test_tool_database.py`
- `docs/developmentRoadmap.md`
- `docs/handover/current.md`
- `Taskfile.yml`

## Verification

Run new metrics tests from `backend/` after placing the two new files:

```bash
python -m pytest tests/test_services/test_retrieval_evaluation.py -vv
```

Existing generator checks from project root:

```bash
python -m pytest agents/tests/test_generator_agent.py -m "not external and not openai" -vv
```

Database-backed tests require a process-scoped `TEST_DATABASE_URL` pointing **only** to `floridaman_test`; use the existing Taskfile command. Do not run destructive test fixtures against production.

## Next action

1. Place and run the two supplied Phase 4.6 metrics files in the confirmed backend structure.
2. Reconcile `docs/developmentRoadmap.md` with completed Phases 4.3–4.5 and in-progress Phase 4.6.
3. Establish a fixed real-headline evaluation corpus and human relevance labels; decide how IDs and query embeddings remain stable.
4. Build a read-only, DB-identity-guarded retrieval runner and capture the first genuine baseline.
5. Separately audit database isolation and strict provenance-schema consumers.
6. Reserve live OpenAI semantic-generation smoke testing for a deliberate, budgeted integration run.

**Bottom line:** Existing offline RAG generator/provenance tests are green. Phase 4.6 metrics are implemented and independently checked; the fixed evaluation corpus, database runner and real baseline results are still outstanding.
