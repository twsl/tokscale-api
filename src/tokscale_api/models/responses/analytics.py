from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from tokscale_api.models.responses.leaderboard_entry import LeaderboardEntry
from tokscale_api.models.responses.leaderboard_stats import LeaderboardStats
from tokscale_api.models.responses.user_profile import DeviceStats, TokenMix, UsageOverTime, UserProfile


class AnalyticsModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class LeaderboardResponse(AnalyticsModel):
    stats: LeaderboardStats
    entries: list[LeaderboardEntry]
    period: str
    sort_by: Annotated[str, Field(alias="sortBy")]
    limit: int
    offset: int
    has_more: Annotated[bool, Field(alias="hasMore")]


class ProfileContribution(AnalyticsModel):
    date: date
    tokens: int
    cost: float
    messages: int


class UserProfileResponse(AnalyticsModel):
    profile: UserProfile
    contributions: list[ProfileContribution]
    token_mix: Annotated[TokenMix, Field(alias="tokenMix")]
    usage: list[UsageOverTime]
    devices: list[DeviceStats]
    period: str
