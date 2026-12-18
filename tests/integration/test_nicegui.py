"""Integration tests for NiceGUI pages."""

from collections.abc import Generator
from dataclasses import replace
import os
from pathlib import Path
from tempfile import gettempdir
from typing import cast
from unittest.mock import AsyncMock

from fastapi import FastAPI
from fastapi.testclient import TestClient
from nicegui import core
import pytest

from tokscale_api.app import create_app
from tokscale_api.core import Settings, UserIdentity


@pytest.fixture(scope="session")
def nicegui_app():
    """Create a single app instance for all NiceGUI tests (session-scoped to avoid NiceGUI global state issues)."""
    # Use a fixed database path for the session
    db_path = Path(gettempdir()) / "tokscale_nicegui_test.db"
    if db_path.exists():
        db_path.unlink()

    settings = Settings(
        verification_url="https://tokscale.ai/device",
        bootstrap_token="tt_test_token",
        bootstrap_user=UserIdentity(username="alice", avatar_url="https://example.com/alice.png"),
        database_url=f"sqlite:///{db_path}",
        require_oauth=False,
    )

    app = create_app(settings=settings)
    yield app

    # Cleanup
    if db_path.exists():
        db_path.unlink()


@pytest.fixture
def client(nicegui_app) -> Generator[TestClient]:
    """Create a TestClient for each test using the shared app instance."""
    with TestClient(nicegui_app) as test_client:
        yield test_client


def test_root_redirects_to_login_when_unauthenticated(client: TestClient) -> None:
    """Test that root path redirects to login when not authenticated."""
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/login"


def test_root_redirects_to_leaderboard_when_authenticated(client: TestClient) -> None:
    """Test that root path redirects to leaderboard when authenticated."""
    response = client.get("/", headers={"Authorization": "Bearer tt_test_token"}, follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/leaderboard"


def test_leaderboard_requires_authentication(client: TestClient) -> None:
    """Test that leaderboard page requires authentication."""
    response = client.get("/leaderboard", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/login"


def test_leaderboard_accessible_when_authenticated(client: TestClient) -> None:
    """Test that leaderboard page is accessible when authenticated."""
    response = client.get("/leaderboard", headers={"Authorization": "Bearer tt_test_token"})
    assert response.status_code == 200
    assert "Leaderboard" in response.text


@pytest.mark.parametrize("dimension", ["models", "agents", "groups"])
@pytest.mark.parametrize("scope", ["all", "mine"])
def test_leaderboard_dimension_scope_is_accessible(client: TestClient, dimension: str, scope: str) -> None:
    response = client.get(
        f"/leaderboard?dimension={dimension}&scope={scope}",
        headers={"Authorization": "Bearer tt_test_token"},
    )

    assert response.status_code == 200
    assert "All" in response.text
    assert "Mine" in response.text


def test_admin_only_leaderboard_redirects_non_admin_and_hides_navigation(client: TestClient) -> None:
    app = cast(FastAPI, client.app)
    original_settings = app.state.settings
    original_core_settings = core.app.state.settings
    admin_settings = replace(original_settings, leaderboard_admin_only=True, admin_usernames=("alice",))
    app.state.settings = admin_settings
    core.app.state.settings = admin_settings
    bob_token = app.state.auth_service.create_token_for_user(UserIdentity(username="bob"))
    bob_headers = {"Authorization": f"Bearer {bob_token}"}
    alice_headers = {"Authorization": "Bearer tt_test_token"}

    try:
        admin_leaderboard = client.get("/leaderboard", headers=alice_headers, follow_redirects=False)
        non_admin_leaderboard = client.get("/leaderboard", headers=bob_headers, follow_redirects=False)
        non_admin_home = client.get("/", headers=bob_headers, follow_redirects=False)
        non_admin_settings = client.get("/settings", headers=bob_headers)
        admin_settings = client.get("/settings", headers=alice_headers)
    finally:
        app.state.settings = original_settings
        core.app.state.settings = original_core_settings

    assert admin_leaderboard.status_code == 200
    assert non_admin_leaderboard.status_code == 302
    assert non_admin_leaderboard.headers["location"] == "/u/bob"
    assert non_admin_home.status_code == 302
    assert non_admin_home.headers["location"] == "/u/bob"
    assert "Leaderboard" not in non_admin_settings.text
    assert "Leaderboard" in admin_settings.text


def test_user_profile_requires_authentication(client: TestClient) -> None:
    """Test that user profile page requires authentication."""
    response = client.get("/u/alice", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/login"


def test_user_profile_accessible_when_authenticated(client: TestClient) -> None:
    """Test that configured users get a profile even before their first submission."""
    response = client.get("/u/alice", headers={"Authorization": "Bearer tt_test_token"})
    assert response.status_code == 200
    assert "not found" not in response.text.lower()
    assert "@alice" in response.text


@pytest.mark.parametrize("path", ["/u/alice", "/u/alice?period=month", "/u/alice?period=week"])
def test_user_profile_period_destinations_are_accessible(client: TestClient, path: str) -> None:
    """Test that every profile period dropdown destination loads for an authenticated user."""
    response = client.get(path, headers={"Authorization": "Bearer tt_test_token"})
    assert response.status_code == 200


def test_user_profile_shows_404_for_nonexistent_user(client: TestClient) -> None:
    """Test that user profile shows 404 for nonexistent user."""
    response = client.get("/u/nonexistent", headers={"Authorization": "Bearer tt_test_token"})
    assert response.status_code == 200
    assert "not found" in response.text.lower()


def test_login_page_accessible(client: TestClient) -> None:
    """Test that login page is accessible without authentication."""
    response = client.get("/login")
    assert response.status_code == 200
    assert "Login" in response.text


def test_login_page_uses_shared_theme(client: TestClient) -> None:
    """Test that the global theme is present on NiceGUI pages."""
    response = client.get("/login")
    assert response.status_code == 200
    assert "--primary: oklch(1 0 0);" in response.text
    assert "tk-header" in response.text
    assert '"primary":"#ffffff"' in response.text
    assert '"secondary":"#2d2d2d"' in response.text
    assert '"tag":"nicegui-dark_mode","props":{"value":true' in response.text


def test_device_page_accessible(client: TestClient) -> None:
    """Test that device authorization page is accessible without authentication."""
    response = client.get("/device")
    assert response.status_code == 200
    assert "Authorize Device" in response.text


def test_local_viewer_accessible_without_authentication(client: TestClient) -> None:
    response = client.get("/local")

    assert response.status_code == 200
    assert "Local viewer" in response.text


def test_profile_redirects_authenticated_user_to_public_profile(client: TestClient) -> None:
    response = client.get("/profile", headers={"Authorization": "Bearer tt_test_token"}, follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/u/alice"


def test_settings_page_requires_authentication(client: TestClient) -> None:
    response = client.get("/settings", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/login"


def test_settings_page_shows_authenticated_account(client: TestClient) -> None:
    client.cookies.set("auth_token", "tt_test_token")
    response = client.get("/settings")
    assert response.status_code == 200
    assert "@alice" in response.text


def test_device_page_shows_oauth_login_when_configured(client: TestClient) -> None:
    """Test that device page offers browser OAuth login when configured."""
    sentinel = object()
    app = cast(FastAPI, client.app)
    previous_oauth_service = getattr(app.state, "oauth_service", sentinel)
    previous_provider_name = getattr(app.state, "oauth_provider_name", sentinel)
    previous_core_oauth_service = getattr(core.app.state, "oauth_service", sentinel)
    previous_core_provider_name = getattr(core.app.state, "oauth_provider_name", sentinel)
    app.state.oauth_service = object()
    app.state.oauth_provider_name = "GitHub"
    core.app.state.oauth_service = app.state.oauth_service
    core.app.state.oauth_provider_name = app.state.oauth_provider_name
    try:
        response = client.get("/device")
    finally:
        if previous_oauth_service is sentinel:
            app.state._state.pop("oauth_service", None)
        else:
            app.state.oauth_service = previous_oauth_service
        if previous_provider_name is sentinel:
            app.state._state.pop("oauth_provider_name", None)
        else:
            app.state.oauth_provider_name = previous_provider_name
        if previous_core_oauth_service is sentinel:
            core.app.state._state.pop("oauth_service", None)
        else:
            core.app.state.oauth_service = previous_core_oauth_service
        if previous_core_provider_name is sentinel:
            core.app.state._state.pop("oauth_provider_name", None)
        else:
            core.app.state.oauth_provider_name = previous_core_provider_name

    assert response.status_code == 200
    assert "Sign in with GitHub" in response.text
    assert "Or enter the device code" in response.text


def test_device_page_skips_oauth_login_when_authenticated_via_cookie(client: TestClient) -> None:
    """Test that an existing auth cookie skips the OAuth login prompt and goes straight to code input."""
    sentinel = object()
    app = cast(FastAPI, client.app)
    previous_oauth_service = getattr(app.state, "oauth_service", sentinel)
    previous_provider_name = getattr(app.state, "oauth_provider_name", sentinel)
    previous_core_oauth_service = getattr(core.app.state, "oauth_service", sentinel)
    previous_core_provider_name = getattr(core.app.state, "oauth_provider_name", sentinel)
    app.state.oauth_service = object()
    app.state.oauth_provider_name = "GitHub"
    core.app.state.oauth_service = app.state.oauth_service
    core.app.state.oauth_provider_name = app.state.oauth_provider_name
    client.cookies.set("auth_token", "tt_test_token")
    try:
        response = client.get("/device")
    finally:
        if previous_oauth_service is sentinel:
            app.state._state.pop("oauth_service", None)
        else:
            app.state.oauth_service = previous_oauth_service
        if previous_provider_name is sentinel:
            app.state._state.pop("oauth_provider_name", None)
        else:
            app.state.oauth_provider_name = previous_provider_name
        if previous_core_oauth_service is sentinel:
            core.app.state._state.pop("oauth_service", None)
        else:
            core.app.state.oauth_service = previous_core_oauth_service
        if previous_core_provider_name is sentinel:
            core.app.state._state.pop("oauth_provider_name", None)
        else:
            core.app.state.oauth_provider_name = previous_core_provider_name

    assert response.status_code == 200
    assert "Signed in as @alice" in response.text
    assert "Sign in with GitHub" not in response.text


def test_device_verification_url_points_to_device_page(client: TestClient) -> None:
    """Test that device auth response sends users to the NiceGUI device page."""
    response = client.post("/api/auth/device", json={"deviceName": "CLI on MacBook-Pro"})
    assert response.status_code == 200
    assert response.json()["verificationUrl"] == "https://tokscale.ai/device"


def test_oauth_callback_sets_cookie_and_redirects_to_leaderboard(mocker, tmp_path: Path) -> None:
    """Test that OAuth callback sets cookie and redirects to leaderboard."""
    # Skip this test because it requires a separate app instance with different settings
    # which conflicts with NiceGUI's global state
    pytest.skip("OAuth test requires separate app instance, conflicts with NiceGUI global state")
