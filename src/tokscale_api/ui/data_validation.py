import json
from typing import Any

from pydantic import ValidationError

from tokscale_api.models.requests import TokenContributionData


def parse_contribution_data(raw: str) -> tuple[TokenContributionData | None, str | None]:
    try:
        payload: Any = json.loads(raw)
    except json.JSONDecodeError as error:
        return None, f"Invalid JSON: {error.msg}"
    try:
        return TokenContributionData(**payload), None
    except ValidationError as error:
        return None, f"Invalid contribution data: {error.errors()[0]['msg']}"
