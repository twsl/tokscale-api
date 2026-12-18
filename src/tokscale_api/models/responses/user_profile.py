from datetime import date, datetime
from typing import Annotated

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG
from tokscale_api.models.requests import DailyContribution


@dataclass(config=MODEL_CONFIG)
class UserProfile:
    username: str
    avatar_url: Annotated[str | None, Field()] = None
    rank: int | None = None
    total_tokens: Annotated[int, Field()] = 0
    total_cost: Annotated[float, Field()] = 0.0
    active_days: Annotated[int, Field()] = 0
    submission_count: Annotated[int, Field()] = 0
    first_submission_at: Annotated[datetime | None, Field()] = None
    last_submission_at: Annotated[datetime | None, Field()] = None


@dataclass(config=MODEL_CONFIG)
class TokenMix:
    input_tokens: Annotated[int, Field()]
    output_tokens: Annotated[int, Field()]
    cache_read_tokens: Annotated[int, Field()]
    cache_write_tokens: Annotated[int, Field()]
    reasoning_tokens: Annotated[int, Field()]


@dataclass(config=MODEL_CONFIG)
class DeviceStats:
    device_id: Annotated[str | None, Field()]
    device_name: Annotated[str | None, Field()]
    total_tokens: Annotated[int, Field()]
    total_cost: Annotated[float, Field()]
    submission_count: Annotated[int, Field()]
    last_submitted_at: Annotated[datetime | None, Field()]
    active_days: Annotated[int, Field()] = 0


@dataclass(config=MODEL_CONFIG)
class UsageOverTime:
    date: date
    total_tokens: Annotated[int, Field()]
    total_cost: Annotated[float, Field()]
    by_model: Annotated[dict[str, int], Field()]
    by_model_cost: Annotated[dict[str, float], Field()] = Field(default_factory=dict)
    by_provider_model: Annotated[dict[str, dict[str, int]], Field()] = Field(default_factory=dict)
    by_provider_model_cost: Annotated[dict[str, dict[str, float]], Field()] = Field(default_factory=dict)


@dataclass(config=MODEL_CONFIG)
class ProfileUsageDetails:
    session_count: Annotated[int, Field()] = 0
    models: list[str] = Field(default_factory=list)
    providers: list[str] = Field(default_factory=list)
    mcp_servers: Annotated[list[str], Field()] = Field(default_factory=list)
