from unittest.mock import AsyncMock
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from tokscale_api.app import create_app
from tokscale_api.core import Settings, UserIdentity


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

    client.app.state.auth_service.approve_device_authorization(
        device_code, client.app.state.auth_service.authenticate_token("tt_test_token")
    )
    completed = client.post("/api/auth/device/poll", json={"deviceCode": device_code})

    assert completed.status_code == 200
    assert completed.json()["status"] == "complete"
    assert completed.json()["user"]["username"] == "alice"
    assert completed.json()["token"].startswith("tt_")


def test_oauth_approves_device_authorization(mocker) -> None:
    settings = Settings(
        verification_url="https://tokscale.ai/oauth/authorize?user_code={user_code}",
        bootstrap_token=None,
        bootstrap_user=None,
        oauth_authorization_url="https://github.com/login/oauth/authorize",
        oauth_avatar_url_field="avatar_url",
        oauth_callback_url="https://tokscale.ai/oauth/callback",
        oauth_client_id="github-client-id",
        oauth_client_secret="github-client-secret",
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
            oauth_client.app.state.oauth_service._oauth_client,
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
    assert query["code_challenge_method"] == ["S256"]
    assert callback_response.status_code == 302
    assert callback_response.headers["location"].endswith("status=complete")
    assert replay_response.status_code == 400
    assert replay_response.json() == {"error": "OAuth authorization is invalid or expired"}
    assert completed.json()["status"] == "complete"
    assert completed.json()["user"]["username"] == "octocat"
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
        oauth_client_secret="github-client-secret",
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
            second_client.app.state.oauth_service._oauth_client,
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
        first_client.app.state.auth_service.approve_device_authorization(
            device_code, first_client.app.state.auth_service.authenticate_token("tt_test_token")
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


def test_submission_reports_invalid_date_range(client: TestClient, authorization_header: dict[str, str]) -> None:
    response = client.post("/api/submit", json=submission_payload(end="2023-12-31"), headers=authorization_header)

    assert response.status_code == 400
    assert response.json()["error"] == "Submission validation failed"
    assert response.json()["details"] == ["Date range is invalid: end date is before start date"]


def test_openapi_exposes_the_specified_contract(client: TestClient) -> None:
    schema = client.app.openapi()

    assert schema["openapi"] == "3.1.0"
    assert set(schema["paths"]) == {"/api/auth/device", "/api/auth/device/poll", "/api/auth/token", "/api/submit"}
    assert schema["paths"]["/api/auth/device"]["post"]["operationId"] == "initiateDeviceAuth"
    assert schema["paths"]["/api/auth/device/poll"]["post"]["operationId"] == "pollDeviceAuth"
    assert schema["paths"]["/api/auth/token"]["get"]["operationId"] == "validateToken"
    assert schema["paths"]["/api/submit"]["post"]["operationId"] == "submitUsage"
    assert schema["paths"]["/api/auth/token"]["get"]["security"] == [{"bearerAuth": []}]
    assert schema["components"]["schemas"]["DeviceAuthRequest"]["properties"]["deviceName"]["maxLength"] == 120
