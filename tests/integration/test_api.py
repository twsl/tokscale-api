from fastapi.testclient import TestClient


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
