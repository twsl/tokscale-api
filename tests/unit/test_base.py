from pydantic import TypeAdapter

from tokscale_api.__about__ import __version__
from tokscale_api.models.requests import TokenContributionData


def test_version() -> None:
    assert __version__ is not None


def test_token_payload_parses_supported_fields() -> None:
    adapter = TypeAdapter(TokenContributionData)
    payload = adapter.validate_python(
        {
            "meta": {
                "generatedAt": "2024-01-15T10:30:00Z",
                "version": "test",
                "dateRange": {"start": "2024-01-15", "end": "2024-01-15"},
            },
            "summary": {
                "totalTokens": 1,
                "totalCost": 0.0,
                "totalDays": 1,
                "activeDays": 1,
                "averagePerDay": 1.0,
                "maxCostInSingleDay": 0.0,
                "clients": [],
                "models": [],
            },
            "years": [],
            "contributions": [],
            "futureField": {"nested": [1, 2, 3]},
        }
    )

    serialized = adapter.dump_python(payload, mode="json", by_alias=True)

    assert serialized["summary"]["totalTokens"] == 1
    assert serialized["meta"]["dateRange"] == {"start": "2024-01-15", "end": "2024-01-15"}
