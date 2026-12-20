from typing import cast
from app.services.headline_service import HeadlineService
from app.db.repositories.headline_repository import HeadlineRepository
from app.config import settings


def test_add_headline_and_stats(db_session):
    service = HeadlineService(db_session)
    created = service.add_headline(
        text="Florida man tests headline and stats",
        is_real=False,
        source_url=None,
    )

    assert created.id is not None

    stats = service.get_stats()
    assert stats["total_headlines"] == 1
    assert stats["fake_headlines"] == 1
    assert stats["real_headlines"] == 0


def test_check_guess_returns_expected_payload(db_session):
    service = HeadlineService(db_session)
    item = service.add_headline(
        text="Florida man steals flamingo from mini-golf course",
        is_real=True,
        source_url="https://example.com/story",
    )

    item_id = cast(int, item.id)
    result = service.check_guess(item_id, True)
    assert result is not None
    assert result["correct"] is True
    assert result["was_real"] is True
    assert result["source_url"] == "https://example.com/story"


def test_duplicate_headline_raises_value_error(db_session):
    service = HeadlineService(db_session)
    service.add_headline("Florida man naps in kayak", False, None)

    try:
        service.add_headline("Florida man naps in kayak", False, None)
        assert False, "Expected ValueError for duplicate headline"
    except ValueError as exc:
        assert "already exists" in str(exc)


def test_get_similar_real_headlines_returns_real_only(
    db_session,
):
    repo = HeadlineRepository(db_session)

    h1 = repo.create(
        text="Florida man steals flamingo",
        is_real=True,
    )

    h2 = repo.create(
        text="Florida man is arrested",
        is_real=True,
    )

    h3 = repo.create(
        text="Florida man wins lottery",
        is_real=False,
    )

    repo.save_embedding(
        h1.id,
        [1.0] * 1536,
        "test",
    )

    repo.save_embedding(
        h2.id,
        [0.9] * 1536,
        "test",
    )

    repo.save_embedding(
        h3.id,
        [1.0] * 1536,
        "test",
    )

    results = repo.get_similar_real_headlines(
        query_embedding=[1.0] * 1536,
        limit=5,
    )

    assert len(results) == 2

    assert all(
        row.is_real
        for row in results
    )

    assert h1.id in {r.id for r in results}
    assert h2.id in {r.id for r in results}
    assert h3.id not in {r.id for r in results}


def test_get_similar_real_headlines_honours_limit(
    db_session,
):
    repo = HeadlineRepository(db_session)

    for i in range(10):
        h = repo.create(
            text=f"Florida man headline {i}",
            is_real=True,
        )
        repo.save_embedding(
            h.id,
            [1.0] * 1536,
            "test",
        )

    results = repo.get_similar_real_headlines(
        query_embedding=[1.0] * 1536,
        limit=1,
    )

    assert len(results) == 1


def test_get_similar_real_headlines_returns_closest_match(
    db_session,
):
    repo = HeadlineRepository(db_session)

    # Valid 1536-dimensional vectors with known cosine distances.
    query_vector = [1.0, 0.0] + [0.0] * 1534
    exact_vector = [1.0, 0.0] + [0.0] * 1534
    close_vector = [0.8, 0.2] + [0.0] * 1534
    far_vector = [0.0, 1.0] + [0.0] * 1534

    exact = repo.create(
        text="Exact match",
        is_real=True,
    )

    close = repo.create(
        text="Close match",
        is_real=True,
    )

    far = repo.create(
        text="Far match",
        is_real=True,
    )

    repo.save_embedding(
        exact.id,
        exact_vector,
        "test",
    )

    repo.save_embedding(
        close.id,
        close_vector,
        "test",
    )

    repo.save_embedding(
        far.id,
        far_vector,
        "test",
    )

    results = repo.get_similar_real_headlines(
        query_embedding=query_vector,
        limit=3,
    )

    assert len(results) == 3
    assert [row.id for row in results] == [
        exact.id,
        close.id,
        far.id,
    ]


def test_get_similar_real_headline_context(
    db_session,
    monkeypatch,
):
    """Verify semantic retrieval and context provenance."""

    repo = HeadlineRepository(db_session)
    service = HeadlineService(db_session)

    dim = settings.embedding_dim

    # Deterministic embeddings with known cosine ranking.
    query_embedding = [1.0, 0.0] + [0.0] * (dim - 2)
    close_embedding = [0.8, 0.2] + [0.0] * (dim - 2)
    far_embedding = [0.0, 1.0] + [0.0] * (dim - 2)

    close = repo.create(
        text="Florida man steals flamingo from garden",
        is_real=True,
        source_url="https://example.com/close",
    )

    far = repo.create(
        text="Florida man arrests himself",
        is_real=True,
        source_url="https://example.com/far",
    )

    fake = repo.create(
        text="Florida man steals imaginary flamingo",
        is_real=False,
    )

    repo.save_embedding(
        close.id,
        close_embedding,
        "test",
    )

    repo.save_embedding(
        far.id,
        far_embedding,
        "test",
    )

    repo.save_embedding(
        fake.id,
        query_embedding,
        "test",
    )

    # Mock embedding generation, not repository retrieval.
    received_text = []

    def mock_generate_embedding(text):
        received_text.append(text)
        return query_embedding

    monkeypatch.setattr(
        service.embedding_service,
        "generate_embedding",
        mock_generate_embedding,
    )

    query_text = "Florida man steals garden flamingo"

    context = service.get_similar_real_headline_context(
        text=query_text,
        limit=3,
    )

    # Query embedding was generated from the supplied text.
    assert received_text == [query_text]

    # Fake headline excluded despite its exact vector match.
    assert len(context) == 2

    # Cosine-distance ranking preserved.
    assert [row["headline_id"] for row in context] == [
        close.id,
        far.id,
    ]

    # Verify context payload and source provenance.
    assert context[0]["text"] == close.text

    assert context[0]["source_url"] == (
        "https://example.com/close"
    )

    assert context[0]["is_real"] is True

    assert context[0]["created_at"] == (
        close.created_at.isoformat()
    )

    assert context[1]["source_url"] == (
        "https://example.com/far"
    )

    assert all(
        row["is_real"] is True
        for row in context
    )
