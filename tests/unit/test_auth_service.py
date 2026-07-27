from datetime import UTC, datetime, timedelta
import re

import pytest

from tokscale_api.core.auth_service import AuthService
from tokscale_api.core.device_authorization_store import DeviceAuthorizationStore
from tokscale_api.core.token_store import TokenStore
from tokscale_api.models.exceptions import DeviceCodeError
from tokscale_api.models.user_identity import UserIdentity


def make_auth_service(*, now=None, expires_in: int = 1800, interval: int = 5) -> AuthService:
    return AuthService(
        token_store=TokenStore(),
        device_authorizations=DeviceAuthorizationStore(),
        verification_url="https://tokscale.ai/device",
        now=now,
        expires_in=expires_in,
        interval=interval,
    )


def test_user_code_matches_cli_expected_format() -> None:
    service = make_auth_service()
    response = service.initiate_device_authorization("CLI on MacBook-Pro")

    assert re.fullmatch(r"[A-Z]{4}-[A-Z]{4}", response.user_code)


def test_poll_device_authorization_reports_expired_after_ttl() -> None:
    clock = {"now": datetime(2024, 1, 1, tzinfo=UTC)}
    service = make_auth_service(now=lambda: clock["now"], expires_in=60)
    initiated = service.initiate_device_authorization("CLI on MacBook-Pro")

    clock["now"] += timedelta(seconds=61)
    response = service.poll_device_authorization(initiated.device_code)

    assert response.status == "expired"
    assert response.error == "Device code expired"
    assert response.token is None


def test_approve_device_authorization_rejects_expired_code() -> None:
    clock = {"now": datetime(2024, 1, 1, tzinfo=UTC)}
    service = make_auth_service(now=lambda: clock["now"], expires_in=60)
    initiated = service.initiate_device_authorization("CLI on MacBook-Pro")

    clock["now"] += timedelta(seconds=61)

    with pytest.raises(DeviceCodeError):
        service.approve_device_authorization(initiated.device_code, UserIdentity(username="alice"))


def test_poll_device_authorization_issues_token_only_once() -> None:
    service = make_auth_service()
    initiated = service.initiate_device_authorization("CLI on MacBook-Pro")
    service.approve_device_authorization(initiated.device_code, UserIdentity(username="alice"))

    first = service.poll_device_authorization(initiated.device_code)
    second = service.poll_device_authorization(initiated.device_code)

    assert first.token is not None
    assert first.token == second.token


def test_token_store_rejects_tokens_without_tt_prefix() -> None:
    store = TokenStore()

    with pytest.raises(ValueError, match="tt_"):
        store.add("bad_token", UserIdentity(username="alice"))


def test_token_store_issue_generates_tt_prefixed_token() -> None:
    store = TokenStore()
    token = store.issue(UserIdentity(username="alice"))

    assert token.startswith("tt_")
    assert store.get(token) == UserIdentity(username="alice")


def test_device_authorization_store_lookup_by_user_code() -> None:
    service = make_auth_service()
    initiated = service.initiate_device_authorization("CLI on MacBook-Pro")

    found = service.device_authorizations.get_by_user_code(initiated.user_code)
    missing = service.device_authorizations.get_by_user_code("ZZZZ-ZZZZ")

    assert found is not None
    assert found.device_code == initiated.device_code
    assert missing is None
