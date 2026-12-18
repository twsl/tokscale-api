from datetime import date, datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field

from tokscale_api.models.base import MODEL_CONFIG
from tokscale_api.models.responses.leaderboard_entry import LeaderboardEntry
from tokscale_api.models.responses.leaderboard_stats import LeaderboardStats
from tokscale_api.models.responses.user_profile import DeviceStats, TokenMix, UsageOverTime, UserProfile


class AnalyticsModel(BaseModel):
    model_config = ConfigDict(MODEL_CONFIG, from_attributes=True)


class LeaderboardResponse(AnalyticsModel):
    stats: LeaderboardStats
    entries: list[LeaderboardEntry]
    period: str
    sort_by: Annotated[str, Field()]
    limit: int
    offset: int
    has_more: Annotated[bool, Field()]


class ProfileContribution(AnalyticsModel):
    date: date
    tokens: int
    cost: float
    messages: int


class UserProfileResponse(AnalyticsModel):
    profile: UserProfile
    contributions: list[ProfileContribution]
    token_mix: Annotated[TokenMix, Field()]
    usage: list[UsageOverTime]
    devices: list[DeviceStats]
    period: str


class FrontendLeaderboardUser(AnalyticsModel):
    rank: int
    user_id: Annotated[str, Field()]
    username: str
    display_name: Annotated[str | None, Field()]
    avatar_url: Annotated[str | None, Field()]
    total_tokens: Annotated[int, Field()]
    total_cost: Annotated[float, Field()]


class FrontendLeaderboardPagination(AnalyticsModel):
    page: int
    limit: int
    total_users: Annotated[int, Field()]
    total_pages: Annotated[int, Field()]
    has_next: Annotated[bool, Field()]
    has_prev: Annotated[bool, Field()]


class FrontendLeaderboardStats(AnalyticsModel):
    ranked_users: Annotated[int, Field()]
    unique_users: Annotated[int, Field()]
    total_tokens: Annotated[int, Field()]
    total_cost: Annotated[float, Field()]


class LegacyLeaderboardEntry(AnalyticsModel):
    rank: int
    username: str
    avatar_url: Annotated[str | None, Field()]
    total_tokens: Annotated[int, Field()]
    total_cost: Annotated[float, Field()]
    submission_count: Annotated[int, Field()]


class FrontendLeaderboardResponse(AnalyticsModel):
    users: list[FrontendLeaderboardUser]
    pagination: FrontendLeaderboardPagination
    stats: FrontendLeaderboardStats
    period: str
    sort_by: Annotated[str, Field()]
    entries: list[LegacyLeaderboardEntry]
    limit: int
    offset: int
    has_more: Annotated[bool, Field()]


class ProfileDateRange(AnalyticsModel):
    start: date | None
    end: date | None


class PublicProfileUser(AnalyticsModel):
    id: str
    username: str
    display_name: Annotated[str | None, Field()]
    avatar_url: Annotated[str | None, Field()]
    created_at: Annotated[datetime | None, Field()]
    rank: int | None
    rank_date_range: Annotated[ProfileDateRange | None, Field()]


class PublicProfileStats(AnalyticsModel):
    total_tokens: Annotated[int, Field()]
    total_cost: Annotated[float, Field()]
    input_tokens: Annotated[int, Field()]
    output_tokens: Annotated[int, Field()]
    cache_read_tokens: Annotated[int, Field()]
    cache_write_tokens: Annotated[int, Field()]
    reasoning_tokens: Annotated[int, Field()]
    submission_count: Annotated[int, Field()]
    active_days: Annotated[int, Field()]
    session_count: Annotated[int, Field()]


class ProfileDayTotals(AnalyticsModel):
    tokens: int
    cost: float
    messages: int


class ProfileTokenBreakdown(AnalyticsModel):
    input: int
    output: int
    cache_read: Annotated[int, Field()]
    cache_write: Annotated[int, Field()]
    reasoning: int


class ProfileModelBreakdown(ProfileTokenBreakdown):
    tokens: int
    cost: float
    messages: int


class ProfileClientBreakdown(AnalyticsModel):
    client: str
    model_id: Annotated[str, Field()]
    models: dict[str, ProfileModelBreakdown]
    tokens: ProfileTokenBreakdown
    cost: float
    messages: int


class ProfileGraphContribution(AnalyticsModel):
    date: date
    timestamp_ms: Annotated[int | None, Field()]
    totals: ProfileDayTotals
    intensity: int
    token_breakdown: Annotated[ProfileTokenBreakdown, Field()]
    clients: list[ProfileClientBreakdown]


class ProfileModelUsage(AnalyticsModel):
    model: str
    tokens: int
    cost: float
    percentage: float


class PublicProfileResponse(AnalyticsModel):
    user: PublicProfileUser
    stats: PublicProfileStats
    date_range: Annotated[ProfileDateRange, Field()]
    chart_range: Annotated[ProfileDateRange, Field()]
    period: str
    updated_at: Annotated[datetime | None, Field()]
    submission_freshness: Annotated[Any | None, Field()]
    clients: list[str]
    models: list[str]
    mcp_servers: Annotated[list[str], Field()]
    has_backfill: Annotated[bool, Field()]
    model_usage: Annotated[list[ProfileModelUsage], Field()]
    contributions: list[ProfileGraphContribution]
    profile: UserProfile
    legacy_contributions: Annotated[list[ProfileContribution], Field()]
    token_mix: Annotated[TokenMix, Field()]
    usage: list[UsageOverTime]
    devices: list[DeviceStats]
