from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import AsyncMock
from urllib.parse import parse_qs, urlparse

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from tokscale_api.app import create_app
from tokscale_api.core import Settings, UserIdentity


def _fastapi_app(client: TestClient) -> FastAPI:
    return cast(FastAPI, client.app)


def test_create_app_requires_oauth_by_default() -> None:
    settings = Settings(
        verification_url="https://tokscale.ai/device",
        bootstrap_token=None,
        bootstrap_user=None,
        database_url="sqlite:///:memory:",
    )

    with pytest.raises(RuntimeError, match="OAuth is required"):
        create_app(settings=settings)


def submission_payload(end: str = "2024-01-15") -> dict[str, object]:
    return {
        "meta": {
            "generatedAt": "2024-01-15T10:30:00Z",
            "version": "1.2.0",
            "dateRange": {"start": "2024-01-01", "end": end},
        },
        "summary": {
            "totalTokens": 50000,
            "totalCost": 1.5,
            "totalDays": 15,
            "activeDays": 1,
            "averagePerDay": 3333.33,
            "maxCostInSingleDay": 1.5,
            "clients": ["claude"],
            "models": ["claude-3-5-sonnet-20241022"],
        },
        "years": [
            {
                "year": "2024",
                "totalTokens": 50000,
                "totalCost": 1.5,
                "range": {"start": "2024-01-01", "end": "2024-01-15"},
            }
        ],
        "contributions": [
            {
                "date": "2024-01-15",
                "totals": {"tokens": 50000, "cost": 1.5, "messages": 42},
                "intensity": 128,
                "tokenBreakdown": {
                    "input": 30000,
                    "output": 20000,
                    "cacheRead": 0,
                    "cacheWrite": 0,
                    "reasoning": 0,
                },
                "clients": [
                    {
                        "client": "claude",
                        "modelId": "claude-3-5-sonnet-20241022",
                        "tokens": {
                            "input": 30000,
                            "output": 20000,
                            "cacheRead": 0,
                            "cacheWrite": 0,
                            "reasoning": 0,
                        },
                        "cost": 1.5,
                        "messages": 42,
                    }
                ],
            }
        ],
    }


def test_device_authorization_lifecycle(client: TestClient) -> None:
    initiated = client.post("/api/auth/device", json={"deviceName": "CLI on MacBook-Pro"})

    assert initiated.status_code == 200
    device_code = initiated.json()["deviceCode"]
    assert client.post("/api/auth/device/poll", json={"deviceCode": device_code}).json() == {"status": "pending"}

    _fastapi_app(client).state.auth_service.approve_device_authorization(
        device_code, _fastapi_app(client).state.auth_service.authenticate_token("tt_test_token")
    )
    completed = client.post("/api/auth/device/poll", json={"deviceCode": device_code})

    assert completed.status_code == 200
    assert completed.json()["status"] == "complete"
    assert completed.json()["user"]["username"] == "alice"
    assert completed.json()["token"].startswith("tt_")


def test_auth_session_uses_cookie_and_logout_clears_it(client: TestClient) -> None:
    session = client.get("/api/auth/session")
    assert session.status_code == 200
    assert session.json()["user"] is None

    client.cookies.set("auth_token", "tt_test_token")
    session = client.get("/api/auth/session")
    assert session.json()["user"] == {
        "username": "alice",
        "avatarUrl": "https://example.com/alice.png",
    }

    logout = client.post("/api/auth/logout")
    assert logout.status_code == 200
    assert logout.json() == {"success": True}
    assert 'auth_token=""' in logout.headers["set-cookie"]
    client.cookies.clear()
    assert client.get("/api/auth/session").json()["user"] is None


def test_device_authorize_requires_cookie_and_approves_user_code(client: TestClient) -> None:
    initiated = client.post("/api/auth/device", json={"deviceName": "CLI"})
    user_code = initiated.json()["userCode"]

    assert client.post("/api/auth/device/authorize", json={"userCode": user_code}).status_code == 401

    client.cookies.set("auth_token", "tt_test_token")
    authorized = client.post("/api/auth/device/authorize", json={"userCode": user_code.lower()})
    assert authorized.status_code == 200
    assert authorized.json() == {"success": True}

    completed = client.post("/api/auth/device/poll", json={"deviceCode": initiated.json()["deviceCode"]})
    assert completed.json()["status"] == "complete"


def test_oauth_approves_device_authorization(mocker) -> None:
    settings = Settings(
        verification_url="https://tokscale.ai/oauth/authorize?user_code={user_code}",
        bootstrap_token=None,
        bootstrap_user=None,
        oauth_authorization_url="https://github.com/login/oauth/authorize",
        oauth_avatar_url_field="avatar_url",
        oauth_callback_url="https://tokscale.ai/oauth/callback",
        oauth_client_id="github-client-id",
        oauth_client_secret="github-client-secret",  # nosec B106
        oauth_scopes="read:user user:email",
        oauth_token_url="https://github.com/login/oauth/access_token",
        oauth_username_field="login",
        oauth_userinfo_url="https://api.github.com/user",
        use_github_oauth=True,
    )
    with TestClient(create_app(settings=settings)) as oauth_client:
        initiated = oauth_client.post("/api/auth/device", json={"deviceName": "CLI on MacBook-Pro"})
        verification_url = initiated.json()["verificationUrl"]

        start_response = oauth_client.get(verification_url, follow_redirects=False)
        query = parse_qs(urlparse(start_response.headers["location"]).query)
        user_from_code = mocker.patch.object(
            _fastapi_app(oauth_client).state.oauth_service._oauth_client,
            "user_from_code",
            new=AsyncMock(return_value=UserIdentity(username="octocat", avatar_url="https://example.com/octocat.png")),
        )
        callback_response = oauth_client.get(
            f"/oauth/callback?code=github-code&state={query['state'][0]}", follow_redirects=False
        )
        replay_response = oauth_client.get(
            f"/oauth/callback?code=github-code&state={query['state'][0]}", follow_redirects=False
        )
        completed = oauth_client.post("/api/auth/device/poll", json={"deviceCode": initiated.json()["deviceCode"]})

    assert start_response.status_code == 302
    assert start_response.headers["location"].startswith("https://github.com/login/oauth/authorize?")
    assert query["response_type"] == ["code"]
    assert query["code_challenge_method"] == ["S256"]
    assert callback_response.status_code == 302
    assert callback_response.headers["location"] == "/leaderboard"
    assert replay_response.status_code == 400
    assert replay_response.json() == {"error": "OAuth authorization is invalid or expired"}
    assert completed.json()["status"] == "complete"
    assert completed.json()["user"]["username"] == "octocat"
    user_from_code.assert_awaited_once()


def test_oauth_direct_login(mocker, settings: Settings) -> None:
    oauth_settings = Settings(
        verification_url="https://tokscale.ai/oauth/authorize?user_code={user_code}",
        bootstrap_token=None,
        bootstrap_user=None,
        database_url=settings.database_url,
        oauth_authorization_url="https://github.com/login/oauth/authorize",
        oauth_avatar_url_field="avatar_url",
        oauth_callback_url="https://tokscale.ai/oauth/callback",
        oauth_client_id="github-client-id",
        oauth_client_secret="github-client-secret",  # nosec B106
        oauth_scopes="read:user user:email",
        oauth_token_url="https://github.com/login/oauth/access_token",
        oauth_username_field="login",
        oauth_userinfo_url="https://api.github.com/user",
        use_github_oauth=True,
    )
    with TestClient(create_app(settings=oauth_settings)) as client:
        # Start direct OAuth login (no device code)
        start_response = client.get("/oauth/login", follow_redirects=False)
        query = parse_qs(urlparse(start_response.headers["location"]).query)

        user_from_code = mocker.patch.object(
            _fastapi_app(client).state.oauth_service._oauth_client,
            "user_from_code",
            new=AsyncMock(return_value=UserIdentity(username="octocat", avatar_url="https://example.com/octocat.png")),
        )

        # Complete OAuth callback
        callback_response = client.get(
            f"/oauth/callback?code=github-code&state={query['state'][0]}", follow_redirects=False
        )

        # Verify token was set in cookie
        assert start_response.status_code == 302
        assert start_response.headers["location"].startswith("https://github.com/login/oauth/authorize?")
        assert callback_response.status_code == 302
        assert callback_response.headers["location"] == "/leaderboard"
        assert "auth_token" in callback_response.cookies

        # Verify token is valid
        token = callback_response.cookies["auth_token"]
        validated = client.get("/api/auth/token", headers={"Authorization": f"Bearer {token}"})
        assert validated.status_code == 200
        assert validated.json()["user"]["username"] == "octocat"
        user_from_code.assert_awaited_once()


def test_oauth_authorization_persists_between_apps(mocker, settings: Settings) -> None:
    oauth_settings = Settings(
        verification_url="https://tokscale.ai/oauth/authorize?user_code={user_code}",
        bootstrap_token=None,
        bootstrap_user=None,
        database_url=settings.database_url,
        oauth_authorization_url="https://github.com/login/oauth/authorize",
        oauth_avatar_url_field="avatar_url",
        oauth_callback_url="https://tokscale.ai/oauth/callback",
        oauth_client_id="github-client-id",
        oauth_client_secret="github-client-secret",  # nosec B106
        oauth_scopes="read:user user:email",
        oauth_token_url="https://github.com/login/oauth/access_token",
        oauth_username_field="login",
        oauth_userinfo_url="https://api.github.com/user",
        use_github_oauth=True,
    )
    with TestClient(create_app(settings=oauth_settings)) as first_client:
        initiated = first_client.post("/api/auth/device", json={"deviceName": "CLI on MacBook-Pro"})
        verification_url = initiated.json()["verificationUrl"]
        start_response = first_client.get(verification_url, follow_redirects=False)
        query = parse_qs(urlparse(start_response.headers["location"]).query)

    with TestClient(create_app(settings=oauth_settings)) as second_client:
        user_from_code = mocker.patch.object(
            _fastapi_app(second_client).state.oauth_service._oauth_client,
            "user_from_code",
            new=AsyncMock(return_value=UserIdentity(username="octocat", avatar_url="https://example.com/octocat.png")),
        )
        callback_response = second_client.get(
            f"/oauth/callback?code=github-code&state={query['state'][0]}", follow_redirects=False
        )
        replay_response = second_client.get(
            f"/oauth/callback?code=github-code&state={query['state'][0]}", follow_redirects=False
        )

    with TestClient(create_app(settings=oauth_settings)) as third_client:
        completed = third_client.post("/api/auth/device/poll", json={"deviceCode": initiated.json()["deviceCode"]})

    assert start_response.status_code == 302
    assert callback_response.status_code == 302
    assert replay_response.status_code == 400
    assert completed.json()["status"] == "complete"
    assert completed.json()["user"]["username"] == "octocat"
    user_from_code.assert_awaited_once()


def test_token_validation_requires_a_known_bearer_token(
    client: TestClient, authorization_header: dict[str, str]
) -> None:
    authenticated = client.get("/api/auth/token", headers=authorization_header)
    unauthenticated = client.get("/api/auth/token")

    assert authenticated.status_code == 200
    assert authenticated.json()["user"]["username"] == "alice"
    assert unauthenticated.status_code == 401
    assert unauthenticated.json() == {"error": "Authentication required"}


def test_submission_is_authenticated_and_idempotent(client: TestClient, authorization_header: dict[str, str]) -> None:
    first = client.post("/api/submit", json=submission_payload(), headers=authorization_header)
    repeated = client.post("/api/submit", json=submission_payload(), headers=authorization_header)

    assert first.status_code == 200
    assert first.json()["metrics"]["sources"] == ["claude"]
    assert repeated.json()["submissionId"] == first.json()["submissionId"]


def test_token_and_device_authorization_persist_between_apps(
    settings: Settings, authorization_header: dict[str, str]
) -> None:
    with TestClient(create_app(settings=settings)) as first_client:
        initiated = first_client.post("/api/auth/device", json={"deviceName": "CLI on MacBook-Pro"})
        device_code = initiated.json()["deviceCode"]
        _fastapi_app(first_client).state.auth_service.approve_device_authorization(
            device_code, _fastapi_app(first_client).state.auth_service.authenticate_token("tt_test_token")
        )

    with TestClient(create_app(settings=settings)) as second_client:
        completed = second_client.post("/api/auth/device/poll", json={"deviceCode": device_code})
        issued_token = completed.json()["token"]

    with TestClient(create_app(settings=settings)) as third_client:
        validated = third_client.get("/api/auth/token", headers={"Authorization": f"Bearer {issued_token}"})
        bootstrap_validated = third_client.get("/api/auth/token", headers=authorization_header)

    assert completed.status_code == 200
    assert completed.json()["status"] == "complete"
    assert validated.status_code == 200
    assert validated.json()["user"]["username"] == "alice"
    assert bootstrap_validated.status_code == 200


def test_submission_idempotency_persists_between_apps(settings: Settings, authorization_header: dict[str, str]) -> None:
    with TestClient(create_app(settings=settings)) as first_client:
        first = first_client.post("/api/submit", json=submission_payload(), headers=authorization_header)

    with TestClient(create_app(settings=settings)) as second_client:
        repeated = second_client.post("/api/submit", json=submission_payload(), headers=authorization_header)

    assert first.status_code == 200
    assert repeated.status_code == 200
    assert repeated.json() == first.json()


def test_submission_merges_by_device_and_preserves_user_totals(
    client: TestClient, authorization_header: dict[str, str]
) -> None:
    first_payload = {**submission_payload(), "device": {"id": "device-one", "name": "Laptop"}}
    first = client.post("/api/submit", json=first_payload, headers=authorization_header)

    bounded_rescan = dict(first_payload)
    bounded_meta = cast(dict[str, object], first_payload["meta"])
    bounded_rescan["meta"] = {**bounded_meta, "generatedAt": "2024-01-16T10:30:00Z"}
    bounded_rescan["scanScope"] = {"fullHistory": False, "parserVersions": {"claude": 1}}
    repeated = client.post("/api/submit", json=bounded_rescan, headers=authorization_header)
    second_device = client.post(
        "/api/submit",
        json={**first_payload, "device": {"id": "device-two", "name": "Desktop"}},
        headers=authorization_header,
    )

    assert first.status_code == repeated.status_code == second_device.status_code == 200
    assert first.json()["submissionId"] == repeated.json()["submissionId"]
    assert repeated.json()["mode"] == "merge"
    assert repeated.json()["metrics"]["totalTokens"] == 50000
    assert second_device.json()["submissionId"] != first.json()["submissionId"]
    assert second_device.json()["metrics"]["totalTokens"] == 100000


def test_settings_token_lifecycle(client: TestClient) -> None:
    client.cookies.set("auth_token", "tt_test_token")
    created = client.post("/api/settings/tokens", json={"name": "My CLI"})

    assert created.status_code == 201
    token = created.json()["token"]
    assert token["name"] == "My CLI"
    assert token["token"].startswith("tt_")
    assert token["id"]

    listed = client.get("/api/settings/tokens")
    assert listed.status_code == 200
    assert listed.json()["tokens"] == [{key: value for key, value in token.items() if key != "token"}]

    revoked = client.delete(f"/api/settings/tokens/{token['id']}")
    assert revoked.status_code == 200
    assert revoked.json() == {"success": True}
    assert client.get("/api/auth/token", headers={"Authorization": f"Bearer {token['token']}"}).status_code == 401


def test_settings_device_can_be_renamed(client: TestClient, authorization_header: dict[str, str]) -> None:
    device_id = "123e4567-e89b-12d3-a456-426614174000"
    payload = {**submission_payload(), "device": {"id": device_id, "name": "Old name"}}
    client.post("/api/submit", json=payload, headers=authorization_header)
    client.cookies.set("auth_token", "tt_test_token")

    response = client.patch(f"/api/settings/devices/{device_id}", json={"name": "Workstation"})

    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "device": {"id": device_id, "deviceKey": device_id, "displayName": "Workstation"},
    }
    devices = client.get("/api/users/alice/devices").json()["devices"]
    assert devices[0]["deviceName"] == "Workstation"


def test_group_list_detail_update_and_delete_match_frontend_contract(client: TestClient) -> None:
    client.cookies.set("auth_token", "tt_test_token")
    created = client.post("/api/groups", json={"name": "Dev Group"})
    assert created.status_code == 201
    slug = created.json()["slug"]

    listed = client.get("/api/groups?page=1&limit=1")
    assert listed.json()["pagination"] == {
        "page": 1,
        "limit": 1,
        "total": 1,
        "totalPages": 1,
        "hasNext": False,
        "hasPrev": False,
    }
    updated = client.patch(
        f"/api/groups/{slug}",
        json={"name": "Updated Group", "description": "Updated", "isPublic": False},
    )
    assert updated.status_code == 200
    assert updated.json()["slug"] == "updated-group"
    assert updated.json()["description"] == "Updated"
    detail = client.get("/api/groups/updated-group")
    assert detail.json()["membership"] == {"role": "owner"}
    assert detail.json()["memberCount"] == 1

    deleted = client.delete("/api/groups/updated-group")
    assert deleted.status_code == 200
    assert deleted.json() == {"success": True}
    assert client.get("/api/groups/updated-group").status_code == 404


def test_submission_reports_invalid_date_range(client: TestClient, authorization_header: dict[str, str]) -> None:
    response = client.post("/api/submit", json=submission_payload(end="2023-12-31"), headers=authorization_header)

    assert response.status_code == 400
    assert response.json()["error"] == "Submission validation failed"
    assert response.json()["details"] == ["Date range is invalid: end date is before start date"]


def test_openapi_exposes_the_specified_contract(client: TestClient) -> None:
    schema = _fastapi_app(client).openapi()

    assert schema["openapi"] == "3.1.0"
    expected_paths = {
        "/api/auth/device",
        "/api/auth/device/poll",
        "/api/auth/token",
        "/api/submit",
        "/api/leaderboard",
        "/api/users/{username}",
    }
    assert expected_paths <= set(schema["paths"])
    assert schema["paths"]["/api/auth/device"]["post"]["operationId"] == "initiateDeviceAuth"
    assert schema["paths"]["/api/auth/device/poll"]["post"]["operationId"] == "pollDeviceAuth"
    assert schema["paths"]["/api/auth/token"]["get"]["operationId"] == "validateToken"
    assert schema["paths"]["/api/submit"]["post"]["operationId"] == "submitUsage"
    assert schema["paths"]["/api/auth/token"]["get"]["security"] == [{"bearerAuth": []}]
    assert schema["components"]["schemas"]["DeviceAuthRequest"]["properties"]["deviceName"]["maxLength"] == 120
    assert schema["paths"]["/api/leaderboard"]["get"]["responses"]["200"]["content"]["application/json"]["schema"][
        "$ref"
    ].endswith("/FrontendLeaderboardResponse")
    assert schema["paths"]["/api/users/{username}"]["get"]["responses"]["200"]["content"]["application/json"]["schema"][
        "$ref"
    ].endswith("/PublicProfileResponse")
    leaderboard_parameters = {
        parameter["name"]: parameter["schema"] for parameter in schema["paths"]["/api/leaderboard"]["get"]["parameters"]
    }
    assert leaderboard_parameters["period"]["pattern"] == "^(all|month|last-month|this_month|week|custom)$"
    assert leaderboard_parameters["sortBy"]["pattern"] == "^(tokens|cost)$"
    assert leaderboard_parameters["page"]["minimum"] == 1
    assert leaderboard_parameters["limit"]["minimum"] == 1
    assert leaderboard_parameters["limit"]["maximum"] == 100
    assert leaderboard_parameters["from"]["anyOf"][0]["pattern"] == r"^\d{4}-\d{2}-\d{2}$"
    group_parameters = {
        parameter["name"]: parameter["schema"] for parameter in schema["paths"]["/api/groups"]["get"]["parameters"]
    }
    assert group_parameters["page"]["minimum"] == 1
    assert group_parameters["limit"]["maximum"] == 100
    username_parameters = {
        parameter["name"]: parameter["schema"]
        for parameter in schema["paths"]["/api/users/{username}/devices"]["get"]["parameters"]
    }
    assert username_parameters["username"]["pattern"] == r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$"
    device_parameters = {
        parameter["name"]: parameter["schema"]
        for parameter in schema["paths"]["/api/settings/devices/{device_id}"]["patch"]["parameters"]
    }
    assert (
        device_parameters["device_id"]["pattern"] == r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
    )
    badge_parameters = {
        parameter["name"]: parameter["schema"]
        for parameter in schema["paths"]["/api/badge/{username}/svg"]["get"]["parameters"]
    }
    assert badge_parameters["username"]["pattern"] == r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$"


def test_public_analytics_endpoints_return_validated_envelopes(
    client: TestClient, authorization_header: dict[str, str]
) -> None:
    submitted = client.post("/api/submit", json=submission_payload(), headers=authorization_header)
    assert submitted.status_code == 200

    leaderboard = client.get("/api/leaderboard")
    profile = client.get("/api/users/alice")

    assert leaderboard.status_code == 200
    assert leaderboard.json()["stats"]["rankedUsers"] == 1
    assert leaderboard.json()["entries"][0]["username"] == "alice"
    assert leaderboard.json()["hasMore"] is False
    assert profile.status_code == 200
    assert profile.json()["profile"]["username"] == "alice"
    assert profile.json()["legacyContributions"][0]["tokens"] == 50000
    assert profile.json()["user"]["username"] == "alice"
    assert profile.json()["stats"]["totalTokens"] == 50000
    assert profile.json()["contributions"][0]["totals"]["tokens"] == 50000


def test_leaderboard_supports_frontend_envelope_and_custom_period(
    client: TestClient, authorization_header: dict[str, str]
) -> None:
    client.post("/api/submit", json=submission_payload(), headers=authorization_header)

    response = client.get("/api/leaderboard?period=custom&from=2024-01-15&to=2024-01-15&page=1&limit=10&search=ali")

    assert response.status_code == 200
    body = response.json()
    assert body["users"][0]["username"] == "alice"
    assert body["users"][0]["userId"] == "alice"
    assert body["pagination"] == {
        "page": 1,
        "limit": 10,
        "totalUsers": 1,
        "totalPages": 1,
        "hasNext": False,
        "hasPrev": False,
    }
    assert body["stats"]["uniqueUsers"] == 1
    assert body["entries"][0]["totalTokens"] == 50000


def test_me_stats_returns_real_daily_token_breakdown(client: TestClient, authorization_header: dict[str, str]) -> None:
    client.post("/api/submit", json=submission_payload(), headers=authorization_header)

    response = client.get("/api/me/stats", headers=authorization_header)

    assert response.status_code == 200
    body = response.json()
    assert body["totalTokens"] == 50000
    assert body["days"] == [
        {"date": "2024-01-15", "tokens": 50000, "inputTokens": 30000, "outputTokens": 20000, "cost": 1.5}
    ]
    assert body["lastSubmittedAt"] == "2024-01-15T10:30:00Z"
    assert body["devices"][0] == {
        "id": "legacy",
        "displayName": "Legacy submissions",
        "lastSubmittedAt": "2024-01-15T10:30:00Z",
    }


def test_user_rank_endpoint_returns_rank_and_validates_username(client: TestClient) -> None:
    client.post("/api/submit", json=submission_payload(), headers={"Authorization": "Bearer tt_test_token"})

    rank = client.get("/api/leaderboard/user/alice")
    assert rank.status_code == 200
    assert rank.json()["username"] == "alice"
    assert rank.json()["rank"] == 1

    invalid = client.get("/api/leaderboard/user/not valid")
    assert invalid.status_code == 400

    missing = client.get("/api/leaderboard/user/nobody")
    assert missing.status_code == 404


def test_user_rank_endpoint_applies_custom_date_range(client: TestClient) -> None:
    payload = submission_payload()
    client.post("/api/submit", json=payload, headers={"Authorization": "Bearer tt_test_token"})

    inside = client.get("/api/leaderboard/user/alice?period=custom&from=2024-01-15&to=2024-01-15")
    outside = client.get("/api/leaderboard/user/alice?period=custom&from=2024-01-01&to=2024-01-14")

    assert inside.status_code == 200
    assert inside.json()["totalTokens"] == 50000
    assert outside.status_code == 404


def test_groups_persist_across_app_instances(settings: Settings) -> None:
    with TestClient(create_app(settings=settings)) as first_client:
        created = first_client.post(
            "/api/groups",
            json={"name": "Persistent Team", "description": "Stored", "isPublic": True},
            headers={"Authorization": "Bearer tt_test_token"},
        )
        assert created.status_code == 201
        slug = created.json()["slug"]

    with TestClient(create_app(settings=settings)) as second_client:
        fetched = second_client.get(f"/api/groups/{slug}")

    assert fetched.status_code == 200
    assert fetched.json()["name"] == "Persistent Team"
    assert fetched.json()["members"][0]["username"] == "alice"


def test_public_profile_returns_not_found_for_unknown_user(client: TestClient) -> None:
    response = client.get("/api/users/nobody")

    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}


def test_submission_with_device_info(client: TestClient, authorization_header: dict[str, str]) -> None:
    """Test submission with device information."""
    payload = {
        **submission_payload(),
        "device": {"id": "device-123", "name": "Test Device"},
    }
    response = client.post("/api/submit", json=payload, headers=authorization_header)
    assert response.status_code == 200
    assert response.json()["metrics"]["sources"] == ["claude"]


def test_submission_with_multiple_contributions(client: TestClient, authorization_header: dict[str, str]) -> None:
    """Test submission with multiple daily contributions."""
    payload = {
        **submission_payload(),
        "contributions": [
            {
                "date": "2024-01-14",
                "totals": {"tokens": 25000, "cost": 0.75, "messages": 21},
                "intensity": 64,
                "tokenBreakdown": {
                    "input": 15000,
                    "output": 10000,
                    "cacheRead": 0,
                    "cacheWrite": 0,
                    "reasoning": 0,
                },
                "clients": [
                    {
                        "client": "claude",
                        "modelId": "claude-3-5-sonnet-20241022",
                        "tokens": {
                            "input": 15000,
                            "output": 10000,
                            "cacheRead": 0,
                            "cacheWrite": 0,
                            "reasoning": 0,
                        },
                        "cost": 0.75,
                        "messages": 21,
                    }
                ],
            },
            {
                "date": "2024-01-15",
                "totals": {"tokens": 50000, "cost": 1.5, "messages": 42},
                "intensity": 128,
                "tokenBreakdown": {
                    "input": 30000,
                    "output": 20000,
                    "cacheRead": 0,
                    "cacheWrite": 0,
                    "reasoning": 0,
                },
                "clients": [
                    {
                        "client": "claude",
                        "modelId": "claude-3-5-sonnet-20241022",
                        "tokens": {
                            "input": 30000,
                            "output": 20000,
                            "cacheRead": 0,
                            "cacheWrite": 0,
                            "reasoning": 0,
                        },
                        "cost": 1.5,
                        "messages": 42,
                    }
                ],
            },
        ],
    }
    response = client.post("/api/submit", json=payload, headers=authorization_header)
    assert response.status_code == 200
    assert response.json()["metrics"]["sources"] == ["claude"]


def test_token_validation_returns_user_info(client: TestClient, authorization_header: dict[str, str]) -> None:
    """Test that token validation returns user information."""
    response = client.get("/api/auth/token", headers=authorization_header)
    assert response.status_code == 200
    data = response.json()
    assert "user" in data
    assert data["user"]["username"] == "alice"


def test_device_authorization_rejects_unknown_device_code(client: TestClient) -> None:
    """Test that polling an unknown device code fails."""
    response = client.post("/api/auth/device/poll", json={"deviceCode": "dc_does-not-exist"})
    assert response.status_code == 400
    assert response.json()["error"] == "Invalid or expired device code"


def test_submission_requires_valid_token(client: TestClient) -> None:
    """Test that submission requires a valid token."""
    response = client.post("/api/submit", json=submission_payload(), headers={"Authorization": "Bearer invalid_token"})
    assert response.status_code == 401
    assert response.json()["error"] == "Invalid or expired token"


def test_device_authorization_with_custom_device_name(client: TestClient) -> None:
    """Test device authorization with custom device name."""
    response = client.post("/api/auth/device", json={"deviceName": "My Custom Device"})
    assert response.status_code == 200
    data = response.json()
    assert "deviceCode" in data
    assert "userCode" in data
    assert "verificationUrl" in data
    assert data["expiresIn"] == 1800
    assert data["interval"] == 5


def test_device_authorization_expires_after_ttl(client: TestClient) -> None:
    """Test that polling a device code past its expiry returns 'expired', as the CLI expects."""
    initiated = client.post("/api/auth/device", json={"deviceName": "CLI on MacBook-Pro"})
    device_code = initiated.json()["deviceCode"]

    store = _fastapi_app(client).state.auth_service.device_authorizations
    authorization = store.get(device_code)
    authorization.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    store.add(authorization)

    response = client.post("/api/auth/device/poll", json={"deviceCode": device_code})

    assert response.status_code == 200
    assert response.json() == {"status": "expired", "error": "Device code expired"}


def test_device_authorization_poll_returns_same_token_on_repeated_polls(client: TestClient) -> None:
    """Test that repeated polls (as the CLI does while waiting) don't reissue a new token each time."""
    initiated = client.post("/api/auth/device", json={"deviceName": "CLI on MacBook-Pro"})
    device_code = initiated.json()["deviceCode"]
    _fastapi_app(client).state.auth_service.approve_device_authorization(
        device_code, _fastapi_app(client).state.auth_service.authenticate_token("tt_test_token")
    )

    first = client.post("/api/auth/device/poll", json={"deviceCode": device_code})
    second = client.post("/api/auth/device/poll", json={"deviceCode": device_code})

    assert first.json()["token"].startswith("tt_")
    assert first.json()["token"] == second.json()["token"]
