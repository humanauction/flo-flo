import os

import pytest
import importlib

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker
from unittest.mock import Mock

from app.config import settings
from app.db.database import Base, get_db
from app.main import app

from app.services.embedding_service import EmbeddingService
# Import models to register SQLAlchemy metadata.
from app.models.headline import Headline  # noqa: F401
from app.models.token_usage import TokenUsage  # noqa: F401
from app.models.generation_audit import GenerationAudit  # noqa: F401

admin_module = importlib.import_module("app.routers.admin")
EXPECTED_TEST_DATABASE = "floridaman_test"


@pytest.fixture(autouse=True)
def mock_openai_embedding_client(monkeypatch):
    """Prevent real OpenAI client creation in backend tests."""

    def mock_init(self):
        self.client = Mock()

        self.client.embeddings.create.return_value = Mock(
            data=[
                Mock(
                    embedding=[1.0] + [0.0] * 1535
                )
            ]
        )

    monkeypatch.setattr(
        EmbeddingService,
        "__init__",
        mock_init,
    )


def _validate_test_database(engine) -> None:
    """Prevent test operations against non-test databases."""

    url = engine.url
    production_url = make_url(settings.database_url)

    if url.get_backend_name() != "postgresql":
        raise RuntimeError(
            "Tests require PostgreSQL."
        )

    if url.database != EXPECTED_TEST_DATABASE:
        raise RuntimeError(
            "Unsafe test database configuration: "
            f"expected {EXPECTED_TEST_DATABASE!r}, "
            f"got {url.database!r}"
        )

    if (
        url.host == production_url.host
        and url.port == production_url.port
        and url.database == production_url.database
    ):
        raise RuntimeError(
            "Test database must not be the production database."
        )

    with engine.connect() as connection:
        actual_database = connection.execute(
            text("SELECT current_database()")
        ).scalar_one()

    if actual_database != EXPECTED_TEST_DATABASE:
        raise RuntimeError(
            "Unsafe database connection: "
            f"connected to {actual_database!r}"
        )


@pytest.fixture(scope="session")
def db_engine():

    test_database_url = os.environ.get("TEST_DATABASE_URL")

    if not test_database_url:
        raise RuntimeError(
            "TEST_DATABASE_URL must be configured."
        )

    url = make_url(test_database_url)

    if (
        url.get_backend_name() != "postgresql"
        or url.database != EXPECTED_TEST_DATABASE
    ):
        raise RuntimeError(
            "TEST_DATABASE_URL must target floridaman_test."
        )

    engine = create_engine(test_database_url)

    try:
        # Validate BEFORE creating or modifying tables.
        _validate_test_database(engine)

        Base.metadata.create_all(bind=engine)

        yield engine

    finally:
        # Do not drop tables automatically.
        engine.dispose()


@pytest.fixture()
def db_session(db_engine):

    # Validate before deleting test data.
    _validate_test_database(db_engine)

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=db_engine,
    )

    session = TestingSessionLocal()

    try:
        # Preserve existing test isolation behaviour.
        for table in reversed(Base.metadata.sorted_tables):
            session.execute(table.delete())

        session.commit()

        yield session

    finally:
        session.rollback()
        session.close()


@pytest.fixture()
def client(db_session, monkeypatch):

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=db_session.bind,
    )

    # admin background jobs should use test database.
    monkeypatch.setattr(
        admin_module,
        "_DB_SESSION_FACTORY",
        TestingSessionLocal,
    )

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as c:
            yield c
    finally:
        app.dependency_overrides.pop(get_db, None)
