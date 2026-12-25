# Flo-Flo: Current Development Handover

## Updated

13 December 2026, following Phase 4.5 provenance verification. Exact completion time not recorded.

## Owner/session

HA / Flo-Flo PostgreSQL RAG, retrieval quality, generator integration and offline CI.

## Objective

Build and verify PostgreSQL/pgvector-backed retrieval, select useful real-headline context for fake-headline generation, and retain auditable retrieval provenance without requiring live OpenAI calls in offline CI.

## Current status

**Phases 4.3 and 4.4: implemented and tested. Phase 4.5: topic-driven semantic retrieval, recency fallback and provenance metadata implemented; user reports all latest tests passing.** No new schema migration was needed for these changes. OpenAI-marked tests remain excluded from routine offline CI. End-to-end live OpenAI generation with semantic context is not yet verified.

## Completed

### PostgreSQL retrieval (Phase 4.3)

- Application migrated to PostgreSQL with pgvector and 1536-dimensional embeddings; embedding and PostgreSQL similarity smoke tests previously succeeded.
- `HeadlineRepository.get_similar_real_headlines(query_embedding, limit)` performs cosine-distance ranking for real headlines with embeddings.
- `HeadlineService.get_similar_real_headline_context(text, limit)` orchestrates query embedding and context conversion.
- Agent database tools expose semantic and recent-real context retrieval.
- `floridaman_test` created for PostgreSQL-backed tests, replacing SQLite where pgvector is required.

### Retrieval quality (Phase 4.4)

- Existing `_select_deterministic_context()` retained for recency selection.
- Added `_select_relevance_context()` to accept already similarity-ranked candidates, filter unusable/duplicate text, prefer source diversity and fill remaining slots in candidate order.
- Five selector tests passed, covering ranking/diversity, deduplication, insufficient candidates, immutability and zero capacity.
- Source-diversity selection can move a lower-ranked item ahead of a higher-ranked same-source item. Do not describe the final output as strictly score-sorted.

### Generator integration and provenance (Phase 4.5)

- `generate_fake_headlines(count=5, topic=None)` supports optional topic-driven retrieval without breaking count-only calls.
- When `settings.rag_enabled` and a non-blank topic are supplied, the generator retrieves similarity-ranked real-headline candidates and applies the relevance selector.
- Otherwise, or when semantic retrieval fails/returns no usable context, the generator uses recency selection.
- Configuration already exists in `backend/app/config.py`: `rag_enabled=False`, `rag_top_k=8`, `rag_max_context_rows=3`; no duplicate settings added.
- `_get_generation_context()` now returns a typed result containing `context`, `retrieval_strategy`, `retrieval_query` and `retrieval_fallback_reason`.
- Semantic retrieval exceptions are distinguished from empty results rather than silently converted to an empty list.
- Existing provenance keys, including `recent_real_context`, remain for compatibility; additional metadata records retrieval strategy/query/fallback reason.
- Fallback reasons: `rag_disabled`, `topic_not_provided`, `semantic_no_results`, `semantic_error`; successful semantic retrieval records `None`.
- `_build_provenance_payload()` and `_append_provenance_to_summary()` pass the new metadata through to the JSON provenance in the generator summary.
- Provenance schema constant remains `PROVENANCE_SCHEMA_VERSION = 1` for this additive change; check any strict downstream schema consumers before relying on that decision.
- The OpenAI prompt wording was recommended to refer to supplied real-headline context rather than exclusively recent context; confirm whether that cosmetic change was applied.
- User reported the revised generator and provenance tests all passing. Exact latest test count was not supplied.

### Test and CI work

- Previously reported PostgreSQL-backed results: repository 5 passed; headline service 6 passed; routers 19 passed (30 across these distinct runs, not a full-suite total).
- Agent database-tool tests passed after explicit `TEST_DATABASE_URL` was supplied; test fixture mocks embedding calls and patches the agent tool's session factory.
- Frontend Jest: 2 suites, 8 tests passed; 63.09% line coverage at last report.
- User reported CI failures resolved, with OpenAI-marked tests excluded for now. Manual integration workflow exists for `external`, `openai` and `all` selections; do not infer that live integration runs passed.
- Offline generator/provenance tests reported green after fixing malformed code snippets. No remaining failing test was reported.

## Key files

- `backend/app/config.py`: RAG and embedding settings.
- `backend/app/db/database.py`: SQLAlchemy engine/session configuration; direct production-session imports remain an audit consideration.
- `backend/tests/conftest.py`: PostgreSQL test fixtures and database safeguards; current complete content has not been re-audited in this handover.
- `backend/tests/test_services/test_headline_service.py`: retrieval/ranking tests.
- `agents/src/agents/generator_agent.py`: both selectors, retrieval strategy, generator integration and provenance.
- `agents/tests/test_generator_agent.py`: selector, strategy, fallback and provenance tests.
- `agents/src/agents/tools/database.py`: database-tool retrieval/persistence integration (import path as shown in the supplied generator).
- `agents/tests/test_tools/test_tool_database.py`: PostgreSQL-backed agent-tool tests and explicit safety guard.
- `.github/workflows/frontend-tests.ci.yml`: frontend tests.
- Manual integration GitHub Actions workflow: filename not established in supplied content.
- `developmentRoadmap.md`: reconcile milestone statuses against verified implementation.

## Database safety: implemented vs still open

### Verified from supplied agent-tool fixture

- Requires explicit `TEST_DATABASE_URL` from the process environment; no fallback to `settings.database_url`.
- Validates PostgreSQL URL and configured database name `floridaman_test`.
- Rejects a connection whose configured host/port/database matches the application database URL.
- Connects and checks `SELECT current_database()` equals `floridaman_test` **before** `Base.metadata.create_all()` and bulk deletion.
- Patches `db_tools.SessionLocal` to a test-specific session factory and mocks embedding generation.
- Uses `create_all()` and clears all registered tables before each test; no `drop_all()` appears in the supplied agent-tool fixture.
- The fixture failed closed when `TEST_DATABASE_URL` was absent; supplying the variable restored green tests.

### Still needs audit

- Review the **actual current** `backend/tests/conftest.py` and all backend/admin session entry points before asserting repository-wide isolation. Earlier reports indicate a strict guard was introduced, but its final content has not been fully inspected here.
- Ensure direct `SessionLocal`, admin `_DB_SESSION_FACTORY`, background jobs and agent tools cannot bypass test-DB redirection.
- Table-wide deletes remain destructive **within the test database** and can interfere with concurrent tests. Consider transaction/savepoint isolation only after checking cross-session admin-job behaviour.
- Prefer a dedicated PostgreSQL test role with no production-database privileges.
- Verify a fresh test database can be initialised using Alembic migrations and pgvector extension setup; `create_all()` alone does not test migration history.
- Never log credential-bearing DSNs or use production records as fixtures.
- Previous pytest-asyncio loop-scope warning is non-blocking; current warning status not rechecked.

## Retrieval contract and caveats

- Semantic retrieval requires a meaningful topic; a generic query such as `Florida man` is not substituted automatically.
- `rag_enabled` defaults to `False`; semantic mode must be enabled deliberately.
- Context is capped by `min(settings.rag_max_context_rows, DEFAULT_CONTEXT_ROWS)`, with a minimum of 1 in the supplied implementation. `DEFAULT_CONTEXT_ROWS` is currently 3.
- `retrieval_strategy` describes the strategy used to select the returned context. A fallback reason explains why recency was chosen.
- The existing `recent_real_context` provenance field can contain semantic context; name retained for compatibility.
- The template fallback concerns headline generation and is separate from retrieval fallback; provider and retrieval strategy must not be conflated.
- No live OpenAI-backed semantic-generation end-to-end result is claimed.

## Verification commands

From project root with the correct virtual environment and an explicitly configured **test-only** database URL:

```bash
python -m py_compile agents/src/agents/generator_agent.py
python -m py_compile agents/tests/test_generator_agent.py
python -m pytest agents/tests/test_generator_agent.py -m "not external and not openai" -vv
python -m pytest agents/tests -m "not external and not openai" -vv
```

For database-tool tests, configure `TEST_DATABASE_URL` to point **only** to `floridaman_test` and run:

```bash
python -m pytest agents/tests/test_tools/test_tool_database.py -vv
```

Historical backend verification:

```bash
python -m pytest backend/tests/test_db/test_repositories.py -vv
python -m pytest backend/tests/test_services/test_headline_service.py -vv
python -m pytest backend/tests/test_routers -vv
```

The commands above are verification recipes, not claims that every command was rerun after the latest provenance edits.

## Next deliverable

Extend or confirm working agents/tests/test_generator_agent.py with:

[ ] test_provenance_semantic_success
[ ] test_provenance_semantic_no_results
[ ] test_provenance_semantic_error
[ ] test_provenance_rag_disabled
[ ] test_provenance_topic_not_provided
[ ] test_provenance_preserves_existing_context

All six should be offline tests using monkeypatching.

**Phase 4.5 completion gate and transition to RAG quality evaluation.**

1. Reconcile `developmentRoadmap.md` with the implemented and green-tested retrieval, selector and generator/provenance work.
2. Add/verify a single offline integration-style generator test that checks selected semantic context flows into the provider call and the _same_ retrieval metadata appears in the final provenance JSON. Existing unit tests alone do not prove this whole path.
3. Audit any consumer of provenance JSON for exact-key/schema assumptions before treating the additive version-1 payload as stable.
4. Design a small, repeatable retrieval-quality evaluation set (query, expected real-headline matches, ordering/diversity/fallback outcomes), using real stored data and no invented benchmark results.
5. Separately, complete the outstanding backend test-DB isolation audit before enabling wider database-backed CI or parallel runs.
6. When deliberately enabled and budgeted, run a controlled live OpenAI semantic-generation smoke test; keep it outside default offline CI.

## Status summary

**Offline tests: user reports green. Retrieval and generator orchestration: implemented. Provenance metadata: implemented and unit-tested. Live OpenAI semantic generation: not yet verified. Database isolation: agent-tool guard inspected; repository-wide audit remains open. No new application schema migration required for the completed generator changes.**
