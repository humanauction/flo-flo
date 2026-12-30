import json
import os
import re
import pytest
from types import SimpleNamespace
import copy
from agents.generator_agent import _select_relevance_context
from agents import generator_agent
from app.config import settings
import asyncio


def _has_real_openai_key() -> bool:
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if not key:
        try:
            from agents.config import config
            key = str(getattr(config, "openai_api_key", "")).strip()
        except Exception:
            key = ""

    return bool(
        key
        and key != "your_key_here"
        and key.startswith("sk-")
    )


def _collect_text_chunks(event) -> list[str]:
    chunks: list[str] = []

    for attr in ("content", "text"):
        value = getattr(event, attr, None)
        if isinstance(value, str) and value.strip():
            chunks.append(value.strip())

    msg = getattr(event, "message", None)
    if msg is not None:
        for attr in ("content", "text"):
            value = getattr(msg, attr, None)
            if isinstance(value, str) and value.strip():
                chunks.append(value.strip())

    messages = getattr(event, "messages", None)
    if isinstance(messages, list):
        for item in messages:
            if isinstance(item, str) and item.strip():
                chunks.append(item.strip())
                continue
            for attr in ("content", "text"):
                value = getattr(item, attr, None)
                if isinstance(value, str) and value.strip():
                    chunks.append(value.strip())

    return chunks


def test_extract_headlines_from_model_text_parses_numbered_lines():
    from agents.generator_agent import _extract_headlines_from_model_text

    text = """
    1. Florida man builds raft from pizza boxes
    2) Florida man wrestles mailbox over parking spot
    - Florida man starts kayak traffic school
    """
    headlines = _extract_headlines_from_model_text(text, limit=3)
    assert headlines == [
        "Florida man builds raft from pizza boxes",
        "Florida man wrestles mailbox over parking spot",
        "Florida man starts kayak traffic school",
    ]


@pytest.mark.external
@pytest.mark.openai
@pytest.mark.skipif(
    not _has_real_openai_key(),
    reason="OPENAI_API_KEY missing; skipping OpenAI integration test",
)
@pytest.mark.asyncio
async def test_generator_agent_with_real_openai_output_quality_shape():
    from agents.generator_agent import create_generator_agent

    agent = create_generator_agent()

    chunks: list[str] = []
    task = (
        "You must call your generate_fake_headlines tool with count=1. "
        "Return only the tool result summary."
    )

    async for event in agent.run_stream(task=task):
        chunks.extend(_collect_text_chunks(event))

    full_text = "\n".join(chunks).strip()
    assert full_text, "Expected non-empty streamed output"

    normalized = " ".join(full_text.lower().split())

    assert "generated" in normalized
    assert (
        "saved" in normalized
        or "skipped" in normalized
        or "invalid" in normalized
    )
    assert normalized not in {"done", "complete", "completed", "ok", "success"}
    assert len(normalized) > 20
    assert "provider: openai_primary" in normalized
    assert "provider: template_fallback" not in normalized
    assert "generation failed:" not in normalized
    assert "generated 1 fake headlines (requested 1)" in normalized
    assert re.search(r"saved \d+ new headlines", normalized)
    assert re.search(
        r"quality:\sinput=1,\skept=1,\sinvalid=0,\sduplicates=0",
        normalized,
    )

    provenance_lines = [
        line for line in full_text.splitlines()
        if line.startswith("Provenance: ")
    ]
    assert provenance_lines

    payloads = [
        json.loads(line[len("Provenance: "):])
        for line in provenance_lines
    ]
    unique_payloads = {
        json.dumps(p, sort_keys=True, ensure_ascii=True)
        for p in payloads
    }
    assert len(unique_payloads) == 1

    provenance = payloads[-1]

    assert provenance["schema_version"] == 1
    assert provenance["provider"] == "openai_primary"
    assert provenance["requested_count"] == 1
    assert isinstance(provenance["recent_real_context"], list)
    assert provenance["recent_real_context_count"] == len(
        provenance["recent_real_context"]
    )
    if provenance["recent_real_context"]:
        assert "is_real" not in provenance["recent_real_context"][0]


def test_generate_fake_headlines_rejects_bool_count():
    from agents.generator_agent import generate_fake_headlines_sync

    output = generate_fake_headlines_sync(True)
    assert output == "Invalid count: bool is not allowed; provide an integer"


def test_generate_fake_headlines_rejects_count_above_template_capacity():
    from agents.generator_agent import (
        TEMPLATE_HEADLINES,
        generate_fake_headlines_sync,
    )

    output = generate_fake_headlines_sync(len(TEMPLATE_HEADLINES) + 1)
    assert output == (
        f"Invalid count: must be between 1 and {len(TEMPLATE_HEADLINES)}"
    )


def test_generate_fake_headlines_quality_summary_format_contract():
    from agents.generator_agent import generate_fake_headlines_sync

    duplicate_templates = [
        "Florida man does one believable and weird thing for local TV cameras",
        "  florida man does one believable and weird thing "
        "for local TV cameras  ",
    ]

    output = generate_fake_headlines_sync(
        count=2,
        headline_provider=lambda _count: duplicate_templates,
        save_fn=lambda payload: f"Saved {len(payload)} new headlines",
    )

    assert "Generated 1 fake headlines (requested 2)" in output
    assert "Notice: requested=2, generated=1 (quality dropped 1)" in output
    assert re.search(
        r"Quality:\s*input=\d+,\s*kept=\d+,\s*invalid=\d+,\s*duplicates=\d+",
        output,
    )


def test_sync_generation_path_does_not_require_openai_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    from agents.generator_agent import generate_fake_headlines_sync

    output = generate_fake_headlines_sync(
        count=1,
        save_fn=lambda payload: f"Saved {len(payload)} new headlines",
    )
    assert "Generated 1 fake headlines" in output


@pytest.mark.asyncio
async def test_openai_provider_parses_string_content():
    from agents.generator_agent import _openai_provider

    class FakeClient:
        async def create(self, messages: object):
            return SimpleNamespace(
                content="1. Florida man invents swamp-powered treadmill\n "
                "2. Florida man opens alligator yoga studio",
            )

    headlines = await _openai_provider(FakeClient(), count=2)
    assert headlines == [
        "Florida man invents swamp-powered treadmill",
        "Florida man opens alligator yoga studio",
    ]


@pytest.mark.asyncio
async def test_openai_provider_returns_empty_when_content_not_string():
    from agents.generator_agent import _openai_provider

    class FakeClient:
        async def create(self, messages: object):
            return SimpleNamespace(content=[])

    headlines = await _openai_provider(FakeClient(), count=2)
    assert headlines == []


def test_generate_fake_headlines_reports_provider_shortfall():
    from agents.generator_agent import (
        MAX_OPENAI_GENERATION_COUNT,
        generate_fake_headlines_sync,
    )

    supplied = [
        (
            "Florida man causes unusual incident number "
            f"{i} at county fair parking lot"
        )
        for i in range(10)
    ]

    output = generate_fake_headlines_sync(
        count=12,
        max_count=MAX_OPENAI_GENERATION_COUNT,
        headline_provider=lambda _count: supplied,
        save_fn=lambda payload: f"Saved {len(payload)} new headlines",
    )

    assert "Generated 10 fake headlines (requested 12)" in output
    assert (
        "Notice: provider shortfall 2 (requested=12, provider_input=10)"
        in output
    )


def test_append_provenance_to_summary_includes_single_json_object():
    from agents.generator_agent import _append_provenance_to_summary

    base_summary = (
        "Generated 1 fake headlines (requested 1)\n"
        "Saved 1 new headlines"
    )
    context_rows = [
        {
            "headline_id": 101,
            "text": "Florida man real context one",
            "source_url": "https://example.com/one",
            "created_at": "2026-04-14T12:00:00+00:00",
            "is_real": True,
        }
    ]

    output = _append_provenance_to_summary(
        base_summary,
        provider="openai_primary",
        requested_count=1,
        recent_real_context=context_rows,
    )

    assert "Provider: openai_primary" in output

    provenance_lines = [
        line for line in output.splitlines()
        if line.startswith("Provenance: ")
    ]
    assert len(provenance_lines) == 1

    payload = json.loads(provenance_lines[0][len("Provenance: "):])
    assert payload["schema_version"] == 1
    assert payload["provider"] == "openai_primary"
    assert payload["requested_count"] == 1
    assert payload["recent_real_context_count"] == 1
    assert payload["recent_real_context"][0]["headline_id"] == 101
    assert "is_real" not in payload["recent_real_context"][0]


def test_select_deterministic_context_filters_dedupes_diversity_and_order():
    from agents.generator_agent import _select_deterministic_context

    candidates = [
        {
            "headline_id": 900,
            "text": "too short",
            "source_url": "https://junk.example/ignored",
            "created_at": "2026-04-16T10:06:00+00:00",
        },
        {
            "headline_id": 610,
            "text": "Florida man opens emergency kayak lane on freeway",
            "source_url": "https://a.example/one",
            "created_at": "2026-04-16T10:05:00+00:00",
        },
        {
            "headline_id": 609,
            "text": "  florida   MAN opens emergency kayak lane on freeway  ",
            "source_url": "https://z.example/dup",
            "created_at": "2026-04-16T10:04:59+00:00",
        },
        {
            "headline_id": 608,
            "text": "Florida man installs snack alarm at city pier",
            "source_url": "https://a.example/two",
            "created_at": "2026-04-16T10:04:00+00:00",
        },
        {
            "headline_id": 607,
            "text": "Florida man launches bait drone over marsh",
            "source_url": "https://b.example/one",
            "created_at": "2026-04-16T10:03:00+00:00",
        },
        {
            "headline_id": 606,
            "text": "Florida man starts alligator choir downtown",
            "source_url": "https://c.example/one",
            "created_at": "2026-04-16T10:02:00+00:00",
        },
    ]

    first = _select_deterministic_context(candidates, cap=3)
    second = _select_deterministic_context(candidates, cap=3)

    # Deterministic and stable ordering.
    assert first == second
    assert [row["headline_id"] for row in first] == [610, 607, 606]

    # Invalid short row dropped.
    assert all(row["headline_id"] != 900 for row in first)

    # Normalized duplicate dropped.
    assert all(row["headline_id"] != 609 for row in first)

    # Source diversity preferred before same-source fill.
    hosts = [row["source_url"].split("/")[2] for row in first]
    assert len(set(hosts)) == 3


# ----------------------------------------------------------------------
# Helper fixtures / data
# ----------------------------------------------------------------------
RELEVANCE_CANDIDATES = [
    {
        "headline_id": 101,
        "text": "Florida man opens emergency kayak lane",
        "source_url": "https://a.example/one",
        "created_at": "2026-04-16T10:05:00+00:00",
    },
    {
        "headline_id": 102,
        "text": "Florida man installs snack alarm",
        "source_url": "https://a.example/two",
        "created_at": "2026-04-16T10:04:00+00:00",
    },
    {
        "headline_id": 103,
        "text": "Florida man launches bait drone",
        "source_url": "https://b.example/one",
        "created_at": "2026-04-16T10:03:00+00:00",
    },
    {
        "headline_id": 104,
        "text": "Florida man starts alligator choir",
        "source_url": "https://c.example/one",
        "created_at": "2026-04-16T10:02:00+00:00",
    },
    {
        "headline_id": 105,
        "text": "  florida MAN opens emergency kayak lane ",
        "source_url": "https://d.example/duplicate",
        "created_at": "2026-04-16T10:01:00+00:00",
    },
    {
        "headline_id": 106,
        "text": "short",
        "source_url": "https://e.example/invalid",
        "created_at": "2026-04-16T10:00:00+00:00",
    },
]


def test_relevance_context_preserves_ranking_with_diversity():
    result = _select_relevance_context(
        copy.deepcopy(RELEVANCE_CANDIDATES),
        cap=3,
    )

    assert [row["headline_id"] for row in result] == [
        101,
        103,
        104,
    ]


def test_relevance_context_removes_normalised_duplicates():
    result = _select_relevance_context(
        copy.deepcopy(RELEVANCE_CANDIDATES),
        cap=10,
    )

    ids = [row["headline_id"] for row in result]

    assert 101 in ids
    assert 105 not in ids


def test_relevance_context_handles_insufficient_candidates():
    candidates = [
        RELEVANCE_CANDIDATES[0],
        RELEVANCE_CANDIDATES[5],
    ]

    result = _select_relevance_context(
        candidates,
        cap=5,
    )

    assert len(result) == 1
    assert result[0]["headline_id"] == 101


def test_relevance_context_does_not_mutate_input():
    candidates = copy.deepcopy(RELEVANCE_CANDIDATES)
    original = copy.deepcopy(candidates)

    _select_relevance_context(
        candidates,
        cap=3,
    )

    assert candidates == original


# ----------------------------------------------------------------------
# Test 5 – invalid candidates are filtered out
# ----------------------------------------------------------------------
def test_relevance_context_zero_capacity():
    result = _select_relevance_context(
        RELEVANCE_CANDIDATES,
        cap=0,
    )

    assert result == []


# Test when RAG is disabled, recency context is used
def test_generation_context_uses_recency_when_rag_disabled(
    monkeypatch,
):
    from agents import generator_agent
    from app.config import settings

    monkeypatch.setattr(settings, "rag_enabled", False)

    recent = [
        {
            "headline_id": 1,
            "text": "Florida man opens emergency kayak lane",
            "source_url": "https://example.com/one",
            "created_at": "2026-04-16T10:00:00+00:00",
        }
    ]

    monkeypatch.setattr(
        generator_agent,
        "_get_recent_real_context",
        lambda limit: recent,
    )

    def unexpected_semantic(*args, **kwargs):
        raise AssertionError(
            "Semantic retrieval should not be called"
        )

    monkeypatch.setattr(
        generator_agent,
        "_get_similar_real_context",
        unexpected_semantic,
    )

    result = generator_agent._get_generation_context(
        topic="alligator",
    )

    assert result["context"][0]["headline_id"] == 1


# Test Semantic retrieval enabled
def test_generation_context_uses_semantic_when_enabled(
    monkeypatch,
):
    from agents import generator_agent
    from app.config import settings

    monkeypatch.setattr(settings, "rag_enabled", True)
    monkeypatch.setattr(settings, "rag_top_k", 8)

    semantic = [
        {
            "headline_id": 10,
            "text": "Florida man steals alligator from garden",
            "source_url": "https://a.example/one",
            "created_at": "2026-04-16T10:00:00+00:00",
        },
        {
            "headline_id": 11,
            "text": "Florida man attempts alligator rescue",
            "source_url": "https://b.example/two",
            "created_at": "2026-04-15T10:00:00+00:00",
        },
    ]

    monkeypatch.setattr(
        generator_agent,
        "_get_similar_real_context",
        lambda text, limit: semantic,
    )

    def unexpected_recency(*args, **kwargs):
        raise AssertionError(
            "Recency should not be called"
        )

    monkeypatch.setattr(
        generator_agent,
        "_get_recent_real_context",
        unexpected_recency,
    )

    result = generator_agent._get_generation_context(
        topic="alligator",
    )

    assert result["context"][0]["headline_id"] == 10
    assert result["context"][1]["headline_id"] == 11
    assert result["retrieval_strategy"] == "semantic"
    assert result["retrieval_query"] == "alligator"
    assert result["retrieval_fallback_reason"] is None


# Test Fallback when semantic retrieval is empty
def test_generation_context_falls_back_to_recency(
    monkeypatch,
):
    from agents import generator_agent
    from app.config import settings

    monkeypatch.setattr(settings, "rag_enabled", True)

    monkeypatch.setattr(
        generator_agent,
        "_get_similar_real_context",
        lambda text, limit: [],
    )

    recent = [
        {
            "headline_id": 20,
            "text": "Florida man builds backyard submarine",
            "source_url": "https://example.com/one",
            "created_at": "2026-04-16T10:00:00+00:00",
        }
    ]

    monkeypatch.setattr(
        generator_agent,
        "_get_recent_real_context",
        lambda limit: recent,
    )

    result = generator_agent._get_generation_context(
        topic="submarine",
    )

    assert result["context"][0]["headline_id"] == 20


# Test Count-only compatibility
def test_generation_context_without_topic_uses_recency(
    monkeypatch,
):
    from agents import generator_agent
    from app.config import settings

    monkeypatch.setattr(settings, "rag_enabled", True)

    recent = [
        {
            "headline_id": 30,
            "text": "Florida man builds floating garden",
            "source_url": "https://example.com/one",
            "created_at": "2026-04-16T10:00:00+00:00",
        }
    ]

    monkeypatch.setattr(
        generator_agent,
        "_get_recent_real_context",
        lambda limit: recent,
    )

    result = generator_agent._get_generation_context()

    assert result["context"][0]["headline_id"] == 30


def test_generation_context_semantic_no_results(monkeypatch):
    from agents import generator_agent
    from app.config import settings

    monkeypatch.setattr(settings, "rag_enabled", True)

    monkeypatch.setattr(
        generator_agent,
        "_get_similar_real_context",
        lambda text, limit: [],
    )

    monkeypatch.setattr(
        generator_agent,
        "_get_recent_real_context",
        lambda limit: [],
    )

    result = generator_agent._get_generation_context(
        topic="alligator",
    )

    assert result["context"] == []
    assert result["retrieval_strategy"] == "recency"
    assert result["retrieval_query"] == "alligator"
    assert (
        result["retrieval_fallback_reason"]
        == "semantic_no_results"
    )


def test_generation_context_semantic_error(monkeypatch):
    from agents import generator_agent
    from app.config import settings

    monkeypatch.setattr(settings, "rag_enabled", True)

    def failing_retrieval(text: str, limit: int):
        raise RuntimeError("Simulated retrieval failure")

    monkeypatch.setattr(
        generator_agent,
        "_get_similar_real_context",
        failing_retrieval,
    )

    monkeypatch.setattr(
        generator_agent,
        "_get_recent_real_context",
        lambda limit: [],
    )

    result = generator_agent._get_generation_context(
        topic="alligator",
    )

    assert result["context"] == []
    assert result["retrieval_strategy"] == "recency"
    assert result["retrieval_query"] == "alligator"
    assert (
        result["retrieval_fallback_reason"]
        == "semantic_error"
    )


def test_provenance_includes_retrieval_metadata():
    from agents.generator_agent import _build_provenance_payload

    payload = _build_provenance_payload(
        provider="openai_primary",
        requested_count=5,
        recent_real_context=[],
        retrieval_strategy="semantic",
        retrieval_query="alligator",
        retrieval_fallback_reason=None,
    )

    assert payload["schema_version"] == 1
    assert payload["provider"] == "openai_primary"
    assert payload["requested_count"] == 5
    assert payload["recent_real_context"] == []
    assert payload["recent_real_context_count"] == 0

    assert payload["retrieval_strategy"] == "semantic"
    assert payload["retrieval_query"] == "alligator"
    assert payload["retrieval_fallback_reason"] is None


@pytest.fixture
def offline_generator(monkeypatch):
    """
    Capture the generator tool without constructing a real
    AutoGen agent or making external API/database calls.

    Exercise retrieval selection, provider invocation,
    and final provenance assembly.
    """

    captured = {}

    class FakeAssistantAgent:
        def __init__(self, **kwargs):
            captured["tools"] = kwargs["tools"]

    monkeypatch.setattr(
        generator_agent,
        "AssistantAgent",
        FakeAssistantAgent,
    )

    monkeypatch.setattr(
        generator_agent,
        "_build_model_client",
        lambda: object(),
    )

    monkeypatch.setattr(
        generator_agent,
        "_get_db_stats_tool",
        lambda: lambda: "Offline database stats",
    )

    async def fake_openai_provider(
        model_client,
        count,
        recent_real_context=None,
    ):
        captured["provider_context"] = recent_real_context
        captured["provider_count"] = count

        return [
            f"Florida man invents unusual garden machine {index}"
            for index in range(count)
        ]

    monkeypatch.setattr(
        generator_agent,
        "_openai_provider",
        fake_openai_provider,
    )

    monkeypatch.setattr(
        generator_agent,
        "_run_coro_blocking",
        lambda coro: asyncio.run(coro),
    )

    def fake_generate_sync(
        count,
        *,
        headline_provider,
        max_count,
        **kwargs,
    ):
        headlines = headline_provider(count)

        captured["generated_headlines"] = headlines

        return (
            f"Generated {len(headlines)} fake headlines "
            f"(requested {count})"
        )

    monkeypatch.setattr(
        generator_agent,
        "generate_fake_headlines_sync",
        fake_generate_sync,
    )

    agent = generator_agent.create_generator_agent()

    tools = captured["tools"]

    generate_tool = next(
        tool
        for tool in tools
        if tool.__name__ == "generate_fake_headlines"
    )

    def run(
        *,
        topic=None,
        count=2,
    ):
        result = generate_tool(
            count=count,
            topic=topic,
        )

        marker = "Provenance: "

        assert marker in result

        provenance_json = result.split(marker, 1)[1]

        provenance = json.loads(provenance_json)

        return result, provenance, agent

    return SimpleNamespace(
        run=run,
        captured=captured,
    )


SEMANTIC_CONTEXT = [
    {
        "headline_id": 101,
        "text": "Florida man rescues alligator from swimming pool",
        "source_url": "https://a.example/story",
        "created_at": "2026-04-16T10:00:00+00:00",
    },
    {
        "headline_id": 102,
        "text": "Florida man opens unusual reptile sanctuary",
        "source_url": "https://b.example/story",
        "created_at": "2026-04-15T10:00:00+00:00",
    },
]

RECENCY_CONTEXT = [
    {
        "headline_id": 201,
        "text": "Florida man builds backyard submarine",
        "source_url": "https://c.example/story",
        "created_at": "2026-04-17T10:00:00+00:00",
    },
]


# Test 1: Semantic success
def test_provenance_semantic_success(
    monkeypatch,
    offline_generator,
):
    monkeypatch.setattr(settings, "rag_enabled", True)
    monkeypatch.setattr(settings, "rag_top_k", 8)

    def fake_semantic(text, limit):
        assert text == "alligator"
        assert limit == 8
        return SEMANTIC_CONTEXT

    monkeypatch.setattr(
        generator_agent,
        "_get_similar_real_context",
        fake_semantic,
    )

    def unexpected_recency(limit):
        raise AssertionError(
            "Recency retrieval must not run"
        )

    monkeypatch.setattr(
        generator_agent,
        "_get_recent_real_context",
        unexpected_recency,
    )

    summary, provenance = offline_generator.run(
        topic="alligator",
    )

    assert provenance["retrieval_strategy"] == "semantic"
    assert provenance["retrieval_query"] == "alligator"
    assert provenance["retrieval_fallback_reason"] is None

    assert [
        row["headline_id"]
        for row in provenance["recent_real_context"]
    ] == [101, 102]

    assert (
        offline_generator.captured["provider_context"]
        == provenance["recent_real_context"]
    )

    assert "Provider: openai_primary" in summary


# Test 2: Semantic retrieval returns nothing
def test_provenance_semantic_no_results(
    monkeypatch,
    offline_generator,
):
    monkeypatch.setattr(settings, "rag_enabled", True)

    monkeypatch.setattr(
        generator_agent,
        "_get_similar_real_context",
        lambda text, limit: [],
    )

    monkeypatch.setattr(
        generator_agent,
        "_get_recent_real_context",
        lambda limit: RECENCY_CONTEXT,
    )

    _, provenance = offline_generator.run(
        topic="alligator",
    )

    assert provenance["retrieval_strategy"] == "recency"
    assert provenance["retrieval_query"] == "alligator"

    assert (
        provenance["retrieval_fallback_reason"]
        == "semantic_no_results"
    )

    assert (
        provenance["recent_real_context"][0]["headline_id"]
        == 201
    )

    assert (
        offline_generator.captured["provider_context"]
        == provenance["recent_real_context"]
    )


# Test 3: Semantic retrieval raises an exception
def test_provenance_semantic_error(
    monkeypatch,
    offline_generator,
):
    monkeypatch.setattr(settings, "rag_enabled", True)

    def failing_semantic(text, limit):
        raise RuntimeError("Simulated retrieval failure")

    monkeypatch.setattr(
        generator_agent,
        "_get_similar_real_context",
        failing_semantic,
    )

    monkeypatch.setattr(
        generator_agent,
        "_get_recent_real_context",
        lambda limit: RECENCY_CONTEXT,
    )

    _, provenance = offline_generator.run(
        topic="alligator",
    )

    assert provenance["retrieval_strategy"] == "recency"
    assert provenance["retrieval_query"] == "alligator"

    assert (
        provenance["retrieval_fallback_reason"]
        == "semantic_error"
    )

    assert (
        provenance["recent_real_context"][0]["headline_id"]
        == 201
    )

    assert (
        offline_generator.captured["provider_context"]
        == provenance["recent_real_context"]
    )


# Test 4: RAG disabled
def test_provenance_rag_disabled(
    monkeypatch,
    offline_generator,
):
    monkeypatch.setattr(settings, "rag_enabled", False)

    def unexpected_semantic(text, limit):
        raise AssertionError(
            "Semantic retrieval must not run"
        )

    monkeypatch.setattr(
        generator_agent,
        "_get_similar_real_context",
        unexpected_semantic,
    )

    monkeypatch.setattr(
        generator_agent,
        "_get_recent_real_context",
        lambda limit: RECENCY_CONTEXT,
    )

    _, provenance = offline_generator.run(
        topic="alligator",
    )

    assert provenance["retrieval_strategy"] == "recency"
    assert provenance["retrieval_query"] is None

    assert (
        provenance["retrieval_fallback_reason"]
        == "rag_disabled"
    )

    assert (
        provenance["recent_real_context"][0]["headline_id"]
        == 201
    )


# Test 5: No topic supplied
def test_provenance_topic_not_provided(
    monkeypatch,
    offline_generator,
):
    monkeypatch.setattr(settings, "rag_enabled", True)

    def unexpected_semantic(text, limit):
        raise AssertionError(
            "Semantic retrieval must not run without a topic"
        )

    monkeypatch.setattr(
        generator_agent,
        "_get_similar_real_context",
        unexpected_semantic,
    )

    monkeypatch.setattr(
        generator_agent,
        "_get_recent_real_context",
        lambda limit: RECENCY_CONTEXT,
    )

    _, provenance = offline_generator.run()

    assert provenance["retrieval_strategy"] == "recency"
    assert provenance["retrieval_query"] is None

    assert (
        provenance["retrieval_fallback_reason"]
        == "topic_not_provided"
    )
    assert (
        provenance["recent_real_context"][0]["headline_id"]
        == 201
    )


# Test 6: Preserve existing provenance fields
def test_provenance_preserves_existing_context(
    monkeypatch,
    offline_generator,
):
    monkeypatch.setattr(settings, "rag_enabled", True)
    monkeypatch.setattr(
        generator_agent,
        "_get_similar_real_context",
        lambda text, limit: SEMANTIC_CONTEXT,
    )

    _, provenance = offline_generator.run(
        topic="alligator",
        count=2,
    )

    assert provenance["schema_version"] == 1
    assert provenance["provider"] == "openai_primary"
    assert provenance["requested_count"] == 2

    assert provenance["recent_real_context_count"] == 2

    assert len(provenance["recent_real_context"]) == 2

    required_fields = {
        "headline_id",
        "text",
        "source_url",
        "created_at",
    }

    for row in provenance["recent_real_context"]:
        assert required_fields.issubset(row.keys())

    assert (
        offline_generator.captured["provider_context"]
        == provenance["recent_real_context"]
    )

    assert offline_generator.captured["provider_count"] == 2
