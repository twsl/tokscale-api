from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from tokscale_api.models.db import Base

SessionFactory = Callable[[], Session]


def database_engine(database_url: str):
    arguments: dict[str, object] = {"future": True}
    if database_url.startswith("sqlite"):
        arguments["connect_args"] = {"check_same_thread": False}
        if database_url in {"sqlite://", "sqlite:///:memory:"}:
            arguments["poolclass"] = StaticPool
    return create_engine(database_url, **arguments)


def database_session_factory(database_url: str) -> sessionmaker[Session]:
    return sessionmaker(database_engine(database_url), expire_on_commit=False)


def init_database(session_factory: sessionmaker[Session]) -> None:
    engine = session_factory.kw["bind"]
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        for table_name in ("api_tokens", "device_authorizations"):
            columns = {column["name"] for column in inspect(connection).get_columns(table_name)}
            if "display_name" not in columns:
                connection.execute(text(f'ALTER TABLE "{table_name}" ADD COLUMN display_name VARCHAR'))


def utc_now() -> datetime:
    return datetime.now(UTC)


def utc_datetime(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)
