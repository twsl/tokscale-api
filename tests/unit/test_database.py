import pytest
from sqlalchemy.pool import StaticPool

from tokscale_api.core.database import (
    database_engine,
    database_provider,
    normalize_database_url,
)


@pytest.mark.parametrize(
    ("database_url", "normalized_url", "provider"),
    [
        (
            "postgresql://tokscale:password@localhost:5432/tokscale",
            "postgresql+psycopg://tokscale:password@localhost:5432/tokscale",
            "postgresql",
        ),
        (
            "postgres://tokscale:password@localhost:5432/tokscale",
            "postgresql+psycopg://tokscale:password@localhost:5432/tokscale",
            "postgresql",
        ),
        (
            "postgresql+psycopg://tokscale:password@localhost:5432/tokscale",
            "postgresql+psycopg://tokscale:password@localhost:5432/tokscale",
            "postgresql",
        ),
    ],
)
def test_postgresql_database_urls(database_url: str, normalized_url: str, provider: str) -> None:
    assert normalize_database_url(database_url) == normalized_url
    assert database_provider(database_url) == provider


def test_postgresql_engine_uses_resilient_pooling() -> None:
    engine = database_engine("postgresql://tokscale:password@localhost:5432/tokscale")

    assert engine.dialect.name == "postgresql"
    assert engine.pool._pre_ping is True


def test_sqlite_memory_engine_uses_static_pool() -> None:
    engine = database_engine("sqlite:///:memory:")

    assert engine.dialect.name == "sqlite"
    assert isinstance(engine.pool, StaticPool)


def test_unsupported_database_provider_fails_fast() -> None:
    with pytest.raises(ValueError, match="Unsupported database provider 'mysql'"):
        database_engine("mysql://tokscale:password@localhost/tokscale")
