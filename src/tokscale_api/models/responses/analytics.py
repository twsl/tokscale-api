from datetime import date, datetime
from typing import Annotated, Any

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


class FrontendLeaderboardUser(AnalyticsModel):
    rank: int
    user_id: Annotated[str, Field(alias="userId")]
    username: str
    display_name: Annotated[str | None, Field(alias="displayName")]
    avatar_url: Annotated[str | None, Field(alias="avatarUrl")]
    total_tokens: Annotated[int, Field(alias="totalTokens")]
    total_cost: Annotated[float, Field(alias="totalCost")]


class FrontendLeaderboardPagination(AnalyticsModel):
    page: int
    limit: int
    total_users: Annotated[int, Field(alias="totalUsers")]
    total_pages: Annotated[int, Field(alias="totalPages")]
    has_next: Annotated[bool, Field(alias="hasNext")]
    has_prev: Annotated[bool, Field(alias="hasPrev")]


class FrontendLeaderboardStats(AnalyticsModel):
    ranked_users: Annotated[int, Field(alias="rankedUsers")]
    unique_users: Annotated[int, Field(alias="uniqueUsers")]
    total_tokens: Annotated[int, Field(alias="totalTokens")]
    total_cost: Annotated[float, Field(alias="totalCost")]


class LegacyLeaderboardEntry(AnalyticsModel):
    rank: int
    username: str
    avatar_url: Annotated[str | None, Field(alias="avatarUrl")]
    total_tokens: Annotated[int, Field(alias="totalTokens")]
    total_cost: Annotated[float, Field(alias="totalCost")]
    submission_count: Annotated[int, Field(alias="submissionCount")]


class FrontendLeaderboardResponse(AnalyticsModel):
    users: list[FrontendLeaderboardUser]
    pagination: FrontendLeaderboardPagination
    stats: FrontendLeaderboardStats
    period: str
    sort_by: Annotated[str, Field(alias="sortBy")]
    entries: list[LegacyLeaderboardEntry]
    limit: int
    offset: int
    has_more: Annotated[bool, Field(alias="hasMore")]


class ProfileDateRange(AnalyticsModel):
    start: date | None
    end: date | None


class PublicProfileUser(AnalyticsModel):
    id: str
    username: str
    display_name: Annotated[str | None, Field(alias="displayName")]
    avatar_url: Annotated[str | None, Field(alias="avatarUrl")]
    created_at: Annotated[datetime | None, Field(alias="createdAt")]
    rank: int | None
    rank_date_range: Annotated[ProfileDateRange | None, Field(alias="rankDateRange")]


class PublicProfileStats(AnalyticsModel):
    total_tokens: Annotated[int, Field(alias="totalTokens")]
    total_cost: Annotated[float, Field(alias="totalCost")]
    input_tokens: Annotated[int, Field(alias="inputTokens")]
    output_tokens: Annotated[int, Field(alias="outputTokens")]
    cache_read_tokens: Annotated[int, Field(alias="cacheReadTokens")]
    cache_write_tokens: Annotated[int, Field(alias="cacheWriteTokens")]
    reasoning_tokens: Annotated[int, Field(alias="reasoningTokens")]
    submission_count: Annotated[int, Field(alias="submissionCount")]
    active_days: Annotated[int, Field(alias="activeDays")]
    session_count: Annotated[int, Field(alias="sessionCount")]


class ProfileDayTotals(AnalyticsModel):
    tokens: int
    cost: float
    messages: int


class ProfileTokenBreakdown(AnalyticsModel):
    input: int
    output: int
    cache_read: Annotated[int, Field(alias="cacheRead")]
    cache_write: Annotated[int, Field(alias="cacheWrite")]
    reasoning: int


class ProfileModelBreakdown(ProfileTokenBreakdown):
    tokens: int
    cost: float
    messages: int


class ProfileClientBreakdown(AnalyticsModel):
    client: str
    model_id: Annotated[str, Field(alias="modelId")]
    models: dict[str, ProfileModelBreakdown]
    tokens: ProfileTokenBreakdown
    cost: float
    messages: int


class ProfileGraphContribution(AnalyticsModel):
    date: date
    timestamp_ms: Annotated[int | None, Field(alias="timestampMs")]
    totals: ProfileDayTotals
    intensity: int
    token_breakdown: Annotated[ProfileTokenBreakdown, Field(alias="tokenBreakdown")]
    clients: list[ProfileClientBreakdown]


class ProfileModelUsage(AnalyticsModel):
    model: str
    tokens: int
    cost: float
    percentage: float


class PublicProfileResponse(AnalyticsModel):
    user: PublicProfileUser
    stats: PublicProfileStats
    date_range: Annotated[ProfileDateRange, Field(alias="dateRange")]
    chart_range: Annotated[ProfileDateRange, Field(alias="chartRange")]
    period: str
    updated_at: Annotated[datetime | None, Field(alias="updatedAt")]
    submission_freshness: Annotated[Any | None, Field(alias="submissionFreshness")]
    clients: list[str]
    models: list[str]
    mcp_servers: Annotated[list[str], Field(alias="mcpServers")]
    has_backfill: Annotated[bool, Field(alias="hasBackfill")]
    model_usage: Annotated[list[ProfileModelUsage], Field(alias="modelUsage")]
    contributions: list[ProfileGraphContribution]
    profile: UserProfile
    legacy_contributions: Annotated[list[ProfileContribution], Field(alias="legacyContributions")]
    token_mix: Annotated[TokenMix, Field(alias="tokenMix")]
    usage: list[UsageOverTime]
    devices: list[DeviceStats]
