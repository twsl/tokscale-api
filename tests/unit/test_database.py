from pathlib import Path

import pytest
from sqlalchemy.pool import StaticPool

from tokscale_api.core import TokenStore, UserIdentity
from tokscale_api.core.database import (
    database_engine,
    database_provider,
    database_session_factory,
    init_database,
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


def test_sqlite_engine_creates_missing_parent_directory(tmp_path: Path) -> None:
    database_path = tmp_path / "missing" / "tokscale-api.db"

    session_factory = database_session_factory(f"sqlite:///{database_path}")
    init_database(session_factory)

    assert database_path.is_file()


def test_token_store_persists_oauth_groups(tmp_path: Path) -> None:
    session_factory = database_session_factory(f"sqlite:///{tmp_path / 'groups.db'}")
    init_database(session_factory)
    token_store = TokenStore(session_factory)

    token = token_store.issue(UserIdentity(username="alice", display_name="Alice", groups=("acme", "acme/platform")))

    identity = token_store.get(token)
    username_identity = token_store.get_by_username("alice")
    assert identity is not None
    assert username_identity is not None
    assert identity.groups == ("acme", "acme/platform")
    assert username_identity.groups == ("acme", "acme/platform")
    identities = token_store.list_identities()
    assert len(identities) == 1
    assert identities[0].username == "alice"
    assert identities[0].groups == ("acme", "acme/platform")

    token_store.merge_groups_for_user("alice", ("wisber", "acme"))

    reconciled = token_store.get_by_username("alice")
    assert reconciled is not None
    assert reconciled.groups == ("acme", "acme/platform", "wisber")


def test_unsupported_database_provider_fails_fast() -> None:
    with pytest.raises(ValueError, match="Unsupported database provider 'mysql'"):
        database_engine("mysql://tokscale:password@localhost/tokscale")
