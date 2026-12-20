from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from tokscale_api.models.db import Base

SessionFactory = Callable[[], Session]

SUPPORTED_DATABASE_PROVIDERS = frozenset({"sqlite", "postgresql"})


def normalize_database_url(database_url: str) -> str:
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1)
    elif database_url.startswith("postgresql://"):
        database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)

    url = make_url(database_url)
    provider = url.get_backend_name()
    if provider not in SUPPORTED_DATABASE_PROVIDERS:
        supported = ", ".join(sorted(SUPPORTED_DATABASE_PROVIDERS))
        raise ValueError(f"Unsupported database provider '{provider}'. Supported providers: {supported}")
    return database_url


def database_provider(database_url: str) -> str:
    return make_url(normalize_database_url(database_url)).get_backend_name()


def database_engine(database_url: str) -> Engine:
    normalized_url = normalize_database_url(database_url)
    provider = database_provider(normalized_url)
    arguments: dict[str, object] = {"future": True}
    if provider == "sqlite":
        database = make_url(normalized_url).database
        if database and database != ":memory:":
            Path(database).parent.mkdir(parents=True, exist_ok=True)
        arguments["connect_args"] = {"check_same_thread": False}
        if normalized_url in {"sqlite://", "sqlite:///:memory:"}:
            arguments["poolclass"] = StaticPool
    elif provider == "postgresql":
        arguments["pool_pre_ping"] = True
        arguments["pool_recycle"] = 1800
    return create_engine(normalized_url, **arguments)


def database_session_factory(database_url: str) -> sessionmaker[Session]:
    return sessionmaker(database_engine(database_url), expire_on_commit=False)


def init_database(session_factory: sessionmaker[Session]) -> None:
    engine = session_factory.kw["bind"]
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        for table_name in ("api_tokens", "device_authorizations"):
            columns = {column["name"] for column in inspect(connection).get_columns(table_name)}
            if "display_name" not in columns:
                if engine.dialect.name == "postgresql":
                    connection.execute(
                        text(f'ALTER TABLE "{table_name}" ADD COLUMN IF NOT EXISTS display_name VARCHAR')
                    )
                else:
                    connection.execute(text(f'ALTER TABLE "{table_name}" ADD COLUMN display_name VARCHAR'))
            if "groups" not in columns:
                if engine.dialect.name == "postgresql":
                    connection.execute(text(f'ALTER TABLE "{table_name}" ADD COLUMN IF NOT EXISTS groups JSON'))
                else:
                    connection.execute(text(f'ALTER TABLE "{table_name}" ADD COLUMN groups JSON'))


def utc_now() -> datetime:
    return datetime.now(UTC)


def utc_datetime(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)
