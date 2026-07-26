from collections.abc import Generator

from fastapi.testclient import TestClient
import pytest

from tokscale_api.app import create_app
from tokscale_api.core import Settings, UserIdentity


@pytest.fixture
def client() -> Generator[TestClient]:
    settings = Settings(
        verification_url="https://tokscale.ai/device",
        bootstrap_token="tt_test_token",
        bootstrap_user=UserIdentity(username="alice", avatar_url="https://example.com/alice.png"),
    )
    with TestClient(create_app(settings=settings)) as test_client:
        yield test_client


@pytest.fixture
def authorization_header() -> dict[str, str]:
    return {"Authorization": "Bearer tt_test_token"}
