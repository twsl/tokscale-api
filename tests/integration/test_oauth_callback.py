"""Integration tests for OAuth callback behavior."""

from pathlib import Path
from typing import cast
from unittest.mock import AsyncMock
from urllib.parse import parse_qs, urlparse

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
import pytest

from tokscale_api.app import create_app
from tokscale_api.core import Settings, UserIdentity
from tokscale_api.ui.auth import get_user_from_request


def _fastapi_app(client: TestClient) -> FastAPI:
    return cast(FastAPI, client.app)


def test_oauth_callback_sets_cookie_and_redirects_to_leaderboard(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """OAuth callback creates a cookie that authenticates the separate NiceGUI app."""
    monkeypatch.setattr("tokscale_api.app.setup_nicegui", lambda application: None)
    oauth_settings = Settings(
        verification_url="https://tokscale.ai/oauth/authorize?user_code={user_code}",
        bootstrap_token=None,
        bootstrap_user=None,
        database_url=f"sqlite:///{tmp_path / 'oauth-callback.db'}",
        oauth_authorization_url="https://issuer.example/oauth/authorize",
        oauth_avatar_url_field="picture",
        oauth_callback_url="https://tokscale.ai/oauth/callback",
        oauth_client_id="oauth-client-id",
        oauth_client_secret="oauth-client-secret",  # nosec B106
        oauth_scopes="openid profile email",
        oauth_token_url="https://issuer.example/oauth/token",
        oauth_username_field="sub",
        oauth_userinfo_url="https://issuer.example/oauth/userinfo",
        oauth_provider_name="Test OAuth",
        require_oauth=True,
    )

    oauth_app = create_app(settings=oauth_settings)
    with TestClient(oauth_app) as client:
        start_response = client.get("/oauth/login", follow_redirects=False)
        query = parse_qs(urlparse(start_response.headers["location"]).query)

        user_from_code = AsyncMock(
            return_value=UserIdentity(
                username="octocat",
                avatar_url="https://example.com/octocat.png",
            )
        )
        monkeypatch.setattr(
            _fastapi_app(client).state.oauth_service._oauth_client,
            "user_from_code",
            user_from_code,
        )

        callback_response = client.get(
            f"/oauth/callback?code=oauth-code&state={query['state'][0]}",
            follow_redirects=False,
        )

        replay_response = client.get(
            f"/oauth/callback?code=oauth-code&state={query['state'][0]}",
            follow_redirects=False,
        )

        token = callback_response.cookies["auth_token"]
        validated = client.get("/api/auth/token", headers={"Authorization": f"Bearer {token}"})
        nicegui_request = Request(
            {
                "type": "http",
                "app": oauth_app,
                "headers": [(b"cookie", f"auth_token={token}".encode())],
            }
        )
        nicegui_user = get_user_from_request(nicegui_request)

    assert start_response.status_code == 302
    assert start_response.headers["location"].startswith("https://issuer.example/oauth/authorize?")
    assert callback_response.status_code == 302
    assert callback_response.headers["location"] == "/leaderboard"
    assert "auth_token" in callback_response.cookies

    set_cookie = callback_response.headers["set-cookie"]
    assert "HttpOnly" in set_cookie
    assert "Secure" in set_cookie
    assert "Path=/" in set_cookie
    assert "SameSite=lax" in set_cookie

    assert replay_response.status_code == 400
    assert replay_response.json() == {"error": "OAuth authorization is invalid or expired"}
    assert validated.status_code == 200
    assert validated.json()["user"]["username"] == "octocat"
    assert nicegui_user is not None
    assert nicegui_user["username"] == "octocat"
    user_from_code.assert_awaited_once()
