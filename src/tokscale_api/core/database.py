from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import create_engine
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
    Base.metadata.create_all(session_factory.kw["bind"])


def utc_now() -> datetime:
    return datetime.now(UTC)


def utc_datetime(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)
