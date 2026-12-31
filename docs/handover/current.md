# Flo-Flo: Current Development Handover

## Updated

Following Phase 4.7 candidate corpus creation and successful local @3/@8 metric tests. Exact timestamp not recorded.

## Objective

Maintain a reproducible, isolated pgvector retrieval-quality benchmark and improve evaluation quality without confusing passing tests with retrieval effectiveness.

## Status

- **4.3 complete:** PostgreSQL/pgvector retrieval, 1536-dimensional embeddings, cosine ranking and real-only filtering.
- **4.4 complete:** relevance and recency selectors; five relevance-selector tests passed.
- **4.5 offline integration complete:** topic-driven semantic retrieval, recency fallback and provenance metadata; six orchestration/provenance tests passed. Live OpenAI generation remains unverified.
- **4.6 complete as engineering pilot:** frozen v1 corpus and embeddings, isolated `floridaman_eval`, guarded loader, read-only direct-pgvector runner, versioned baseline JSON.
- **4.7 in progress:** v2 candidate corpus expanded to nine records and eight queries; relevance review pending; @3/@8 metrics helper and two tests **passed locally**.
- Routine CI remains offline; OpenAI-marked tests excluded.

## Completed retrieval and generator contracts

- `HeadlineRepository.get_similar_real_headlines(query_embedding, limit)` returns `list[Headline]`, filters real embedded headlines, orders by cosine distance, caps at 20.
- `HeadlineService.get_similar_real_headline_context(text, limit)` embeds queries and produces context payloads.
- `_select_deterministic_context()` selects recent records; `_select_relevance_context()` selects similarity-ranked records with text deduplication and source diversity (which may change strict score order).
- `generate_fake_headlines(count=5, topic=None)` retains count-only compatibility. Semantic retrieval requires `rag_enabled=True` and a nonblank topic; otherwise recency is used.
- Existing settings: `rag_enabled=False`, `rag_top_k=8`, `rag_max_context_rows=3`.
- `_get_generation_context()` returns `context`, `retrieval_strategy`, `retrieval_query`, `retrieval_fallback_reason`.
- Fallback reasons: `rag_disabled`, `topic_not_provided`, `semantic_no_results`, `semantic_error`; semantic success uses `None`.
- Provenance retains `recent_real_context` and adds retrieval metadata under schema version 1; strict consumers remain to be audited.
- OpenAI-to-template provider fallback is separate from retrieval fallback.

## Test and CI history

- Backend PostgreSQL suites previously reported: repository 5 passed, headline service 6 passed, router 19 passed (30 across distinct suites, not full-suite total).
- Five relevance-selector tests passed; six generator provenance integration tests passed.
- Frontend Jest last reported: 2 suites, 8 tests passed, 63.09% line coverage.
- Pure retrieval metrics: 13 tests passed in isolated execution; dataset validator: 18 tests passed in isolated execution. User later reported local tests green.
- Corpus loader offline safety tests reported green.
- **Latest:** `test_cutoffs_three_and_eight` and `test_reject_duplicate_cutoffs`: **2 passed locally** in `backend/tests/test_services/test_retrieval_eval_cutoffs.py`.
- Agents CI `ModuleNotFoundError: app` resolved by installing sibling backend package in agents job. Taskfile command added for process-scoped test DB environment.

## Phase 4.6 immutable v1 baseline

- Corpus ID: `flo-flo-pilot-v1`.
- Frozen embeddings: `text-embedding-3-small`, 1536 dimensions. Do not overwrite.
- `floridaman_eval` provisioned separately; local PostgreSQL client 18.7, pgvector 0.8.7, Alembic `af06c5742fe2 (head)`.
- Guarded loader inserted four real records (IDs 1–4), all with embeddings; runner completed successfully.
- Dataset: four headlines, five queries, k=8.
- **Mean Precision@8 0.15; Recall@8 1.0; MRR@8 1.0.** q001–q004 each precision 0.125; q005 precision 0.25; all recall and reciprocal rank 1.0.
- Corpus SHA-256: `949bd5ea9b7b68b75d5a7f061c51c2f17a153fc2471f479f14e46d1b78434e8e`.
- Cases SHA-256: `9bc81e09d9105741535f8b47bbc4f737ef0c27b4dfe892d3c2d1462af3495670`.
- Baseline file: `backend/tests/fixtures/retrieval_eval_baseline_v1.json`.
- **Limitations:** four records are fewer than k=8; labels are provisional; the runner uses direct pgvector SQL rather than the repository method. This is an engineering baseline, not a production retrieval-quality estimate.

## Phase 4.7 current changes

### V2 candidate data

- `backend/tests/fixtures/retrieval_eval_corpus_v2.json`: nine source-backed paraphrased incident descriptions, preserving v1's four records and adding five.
- `backend/tests/fixtures/retrieval_eval_cases_v2.json`: eight queries with proposed relevant `eval_id` sets.
- `backend/tests/fixtures/retrieval_eval_label_review_v2.json`: records outstanding relevance decisions; review status `awaiting_independent_human_review`.
- V2 candidate ID: `flo-flo-pilot-v2-candidate`.
- Candidate validator passed: nine headlines, eight queries and all relevance references resolved. Dataset validator tests passed in the project `.venv`: **18 passed**.
- `backend/tests/fixtures/retrieval_eval_label_review_v2.json` now records all 72 query/headline pairs: 15 candidate positives and 57 candidate negatives. Every `human_judgment` and rationale remains pending; overall review status is still `awaiting_independent_human_review`.
- The v2 cases remain proposed, not final. Human review and approval are still required before creating final cases or freezing embeddings.
- **Do not treat proposed labels as approved ground truth.** Review every query against every headline, including proposed negatives. Broad queries q006–q008 especially need attention.
- **No v2 embedding snapshot, database load or baseline exists yet.** The v1 loader and freeze script use fixed v1 filenames; do not point them at v2 without a separate version-safe implementation.

### Multi-cutoff metrics

- New `backend/app/services/retrieval_eval_cutoffs.py` implements `evaluate_cutoffs(cases, cutoffs=(3, 8))` using the existing `evaluate_dataset()` metrics, without re-running retrieval.
- New `backend/tests/test_services/test_retrieval_eval_cutoffs.py`: **2 passed locally**, reported by user.
- To integrate with `backend/scripts/evaluate_retrieval.py`, replace its `evaluate_dataset` import with `evaluate_cutoffs`, and call `evaluate_cutoffs(evaluated, cutoffs=(3, 8))` after collecting ranked IDs. **Application of this runner change is not yet confirmed.**
- Report format becomes `report["by_cutoff"]["3"]` and `report["by_cutoff"]["8"]`; preserve the immutable v1 report separately.
- These tests validate arithmetic and aggregation, **not** measured Precision@3/Recall@3/MRR@3 on v1 or v2.

## Database safety

- `backend/tests/conftest.py` requires explicit `TEST_DATABASE_URL`, validates configured/live `floridaman_test`, and checks identity before table creation/deletion; no automatic `drop_all()`.
- `db_session` clears all registered test tables; avoid parallel runs and never target evaluation or production DB.
- FastAPI test overrides `get_db` and admin `_DB_SESSION_FACTORY`; agent tool tests patch their own `SessionLocal` and mock embeddings.
- Evaluation loader accepts only `floridaman_eval`, validates snapshot, refuses nonempty headline tables, inserts transactionally; the evaluator requests read-only transactions and verifies DB identity.
- Outstanding: audit direct sessions/background jobs and use dedicated restricted DB roles. Never print credential-bearing DSNs.

## Verification

From `backend/`:

```bash
python -m pytest tests/test_services/test_retrieval_eval_cutoffs.py -vv
python -m pytest tests/test_services/test_retrieval_eval_dataset.py -vv
python -m pytest tests/test_services/test_retrieval_evaluation.py -vv
```

For existing v1 evaluation only (no writes):

```bash
EVAL_DATABASE_URL="postgresql://guns4kids@localhost:5432/floridaman_eval" \
python scripts/evaluate_retrieval.py
```

Do not rerun the v1 loader or regenerate its frozen embeddings. The evaluation DB is not the general-purpose test database.

## Next deliverable

1. **Review and finalise v2 relevance labels** against all nine records. Fix any disputed matches and save a final versioned dataset; don't silently change v1.
2. Run the existing dataset validator against the v2 files and record its result.
3. Confirm the @3/@8 helper is wired into the evaluation runner and add a regression test for the report shape if needed.
4. Implement version-safe v2 embedding freezing, isolated loading and evaluation without overwriting v1 files or contaminating `floridaman_eval`.
5. Capture a separate v2 @3/@8 baseline, then compare with v1 cautiously because the corpus and query set differ.
6. Compare direct pgvector ranking against the actual `HeadlineRepository` method using the same frozen corpus and vectors.
7. Reconcile `docs/developmentRoadmap.md`, audit provenance consumers and complete outstanding DB-role/isolation review. Live OpenAI generation remains a separate, budgeted smoke test.

**Bottom line:** v1 engineering baseline preserved. Phase 4.7 v2 candidate expanded; two multi-cutoff tests green. Human label approval and genuine v2 retrieval measurements remain outstanding.
