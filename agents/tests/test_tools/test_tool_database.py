import json
import os
from typing import Any, cast

import pytest

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from agents.tools import database as db_tools

from app.config import settings
from app.db.database import Base
from app.services.embedding_service import EmbeddingService

# Register all models with SQLAlchemy metadata.
from app.models.headline import Headline  # noqa: F401
from app.models.token_usage import TokenUsage  # noqa: F401
from app.models.generation_audit import GenerationAudit  # noqa: F401


EXPECTED_TEST_DATABASE = "floridaman_test"

vscode_lsp_terminal_prompt_tracker = {}


@pytest.fixture()
def tool_db_session_factory(monkeypatch):
    """
    Provide a PostgreSQL session factory for agent database-tool tests.

    Validates database identity before modifying data.
    Redirects agent tools to the test database.
    Mocks embedding generation to prevent external API calls.
    """

    test_database_url = os.environ.get("TEST_DATABASE_URL")

    if not test_database_url:
        raise RuntimeError(
            "TEST_DATABASE_URL must be configured"
        )

    url = make_url(test_database_url)
    production_url = make_url(settings.database_url)

    if (
        url.get_backend_name() != "postgresql"
        or url.database != EXPECTED_TEST_DATABASE
    ):
        raise RuntimeError(
            "Agent tests must use floridaman_test"
        )

    if (
        url.host == production_url.host
        and url.port == production_url.port
        and url.database == production_url.database
    ):
        raise RuntimeError(
            "Test database must not be the production database"
        )

    engine = create_engine(test_database_url)

    try:
        with engine.connect() as connection:
            actual_database = connection.execute(
                text("SELECT current_database()")
            ).scalar_one()

        if actual_database != EXPECTED_TEST_DATABASE:
            raise RuntimeError(
                "Unsafe database connection: "
                f"connected to {actual_database!r}"
            )

        # Create missing tables without dropping existing ones.
        Base.metadata.create_all(bind=engine)

        TestingSessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=engine,
        )

        # Redirect agent database operations.
        monkeypatch.setattr(
            db_tools,
            "SessionLocal",
            TestingSessionLocal,
        )

        def mock_init(self):
            self.client = None

        monkeypatch.setattr(
            EmbeddingService,
            "__init__",
            mock_init,
        )

        # Mock embedding generation.
        # Valid non-zero 1536-dimensional vector.
        mock_embedding = (
            [1.0] + [0.0] * (settings.embedding_dim - 1)
        )

        def mock_generate_embedding(
            self,
            text: str,
        ) -> list[float]:
            return mock_embedding.copy()

        monkeypatch.setattr(
            EmbeddingService,
            "generate_embedding",
            mock_generate_embedding,
        )

        # Reset test data before each test.
        with TestingSessionLocal() as session:
            for table in reversed(Base.metadata.sorted_tables):
                session.execute(table.delete())

            session.commit()

        yield TestingSessionLocal

    finally:
        engine.dispose()


def test_save_headlines_to_db_and_stats_offline(
    tool_db_session_factory,
):
    payload = [
        {
            "text": "Florida man tests offline CI pipeline",
            "is_real": False,
            "source_url": None,
        }
    ]

    first_save = db_tools.save_headlines_to_db(payload)
    second_save = db_tools.save_headlines_to_db(payload)
    stats = db_tools.get_db_stats()

    assert "Saved 1" in first_save

    assert (
        "skipped 1" in second_save
        or "Saved 0" in second_save
    )

    assert "Total:" in stats
    assert "Fake:" in stats


def test_save_headlines_to_db_rejects_non_list_payload(
    tool_db_session_factory,
):
    bad_payload = cast(
        Any,
        {"text": "bad payload"},
    )

    result = db_tools.save_headlines_to_db(bad_payload)

    assert "Invalid payload" in result


def test_save_headlines_to_db_counts_invalid_entries(
    tool_db_session_factory,
):
    payload = [
        {
            "text": "   ",
            "is_real": True,
        },
        {
            "text": "Florida man valid",
            "is_real": False,
            "source_url": None,
        },
        {
            "text": "Florida man invalid bool",
            "is_real": "false",
        },
    ]

    result = db_tools.save_headlines_to_db(payload)

    assert "Saved 1" in result
    assert "invalid" in result


def test_get_recent_real_headline_context_filters_and_orders(
    tool_db_session_factory,
):
    db_tools.save_headlines_to_db(
        [
            {
                "text": "Florida man old real tool context",
                "is_real": True,
                "source_url": "https://example.com/old",
            }
        ]
    )

    db_tools.save_headlines_to_db(
        [
            {
                "text": "Florida man fake tool context",
                "is_real": False,
                "source_url": None,
            }
        ]
    )

    db_tools.save_headlines_to_db(
        [
            {
                "text": "Florida man new real tool context",
                "is_real": True,
                "source_url": "https://example.com/new",
            }
        ]
    )

    latest = db_tools.get_recent_real_headline_context(
        limit=1
    )

    assert len(latest) == 1
    assert latest[0]["text"] == (
        "Florida man new real tool context"
    )

    rows = db_tools.get_recent_real_headline_context(
        limit=3
    )

    assert [row["text"] for row in rows] == [
        "Florida man new real tool context",
        "Florida man old real tool context",
    ]

    assert all(row["is_real"] is True for row in rows)


def test_recent_real_context_is_json_serializable(
    tool_db_session_factory,
):
    db_tools.save_headlines_to_db(
        [
            {
                "text": "Florida man old real context json",
                "is_real": True,
                "source_url": "https://example.com/old",
            }
        ]
    )

    db_tools.save_headlines_to_db(
        [
            {
                "text": "Florida man fake context json",
                "is_real": False,
                "source_url": None,
            }
        ]
    )

    db_tools.save_headlines_to_db(
        [
            {
                "text": "Florida man new real context json",
                "is_real": True,
                "source_url": "https://example.com/new",
            }
        ]
    )

    rows = db_tools.get_recent_real_headline_context(
        limit=3
    )

    assert isinstance(rows, list)

    assert all(
        isinstance(row, dict)
        for row in rows
    )

    required = {
        "headline_id",
        "text",
        "source_url",
        "created_at",
        "is_real",
    }

    assert all(
        required.issubset(row.keys())
        for row in rows
    )

    assert all(
        row["is_real"] is True
        for row in rows
    )

    payload = {
        "provenance": {
            "recent_real_context": rows,
        }
    }

    serialized = json.dumps(payload)
    decoded = json.loads(serialized)

    assert (
        decoded["provenance"]["recent_real_context"]
        == rows
    )
