from datetime import date, datetime
from typing import Annotated

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG
from tokscale_api.models.requests import DailyContribution


@dataclass(config=MODEL_CONFIG)
class UserProfile:
    username: str
    avatar_url: Annotated[str | None, Field(alias="avatarUrl")] = None
    rank: int | None = None
    total_tokens: Annotated[int, Field(alias="totalTokens")] = 0
    total_cost: Annotated[float, Field(alias="totalCost")] = 0.0
    active_days: Annotated[int, Field(alias="activeDays")] = 0
    submission_count: Annotated[int, Field(alias="submissionCount")] = 0
    first_submission_at: Annotated[datetime | None, Field(alias="firstSubmissionAt")] = None
    last_submission_at: Annotated[datetime | None, Field(alias="lastSubmissionAt")] = None


@dataclass(config=MODEL_CONFIG)
class TokenMix:
    input_tokens: Annotated[int, Field(alias="inputTokens")]
    output_tokens: Annotated[int, Field(alias="outputTokens")]
    cache_read_tokens: Annotated[int, Field(alias="cacheReadTokens")]
    cache_write_tokens: Annotated[int, Field(alias="cacheWriteTokens")]
    reasoning_tokens: Annotated[int, Field(alias="reasoningTokens")]


@dataclass(config=MODEL_CONFIG)
class DeviceStats:
    device_id: Annotated[str | None, Field(alias="deviceId")]
    device_name: Annotated[str | None, Field(alias="deviceName")]
    total_tokens: Annotated[int, Field(alias="totalTokens")]
    total_cost: Annotated[float, Field(alias="totalCost")]
    submission_count: Annotated[int, Field(alias="submissionCount")]
    last_submitted_at: Annotated[datetime | None, Field(alias="lastSubmittedAt")]
    active_days: Annotated[int, Field(alias="activeDays")] = 0


@dataclass(config=MODEL_CONFIG)
class UsageOverTime:
    date: date
    total_tokens: Annotated[int, Field(alias="totalTokens")]
    total_cost: Annotated[float, Field(alias="totalCost")]
    by_model: Annotated[dict[str, int], Field(alias="byModel")]
    by_model_cost: Annotated[dict[str, float], Field(alias="byModelCost")] = Field(default_factory=dict)
    by_provider_model: Annotated[dict[str, dict[str, int]], Field(alias="byProviderModel")] = Field(
        default_factory=dict
    )
    by_provider_model_cost: Annotated[dict[str, dict[str, float]], Field(alias="byProviderModelCost")] = Field(
        default_factory=dict
    )


@dataclass(config=MODEL_CONFIG)
class ProfileUsageDetails:
    session_count: Annotated[int, Field(alias="sessionCount")] = 0
    models: list[str] = Field(default_factory=list)
    providers: list[str] = Field(default_factory=list)
    mcp_servers: Annotated[list[str], Field(alias="mcpServers")] = Field(default_factory=list)
