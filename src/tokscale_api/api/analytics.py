from datetime import date
import re
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request

from tokscale_api.models.responses import (
    LeaderboardEntry,
    LeaderboardResponse,
    ProfileContribution,
    UserProfileResponse,
)

router = APIRouter(prefix="/api", tags=["Analytics"])
GITHUB_USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")


@router.get("/leaderboard", response_model=LeaderboardResponse, operation_id="getLeaderboard")
def get_leaderboard(
    request: Request,
    period: Annotated[str, Query(pattern="^(all|month|this_month|week)$")] = "all",
    sort_by: Annotated[str, Query(alias="sortBy", pattern="^(tokens|cost)$")] = "tokens",
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> LeaderboardResponse:
    service = request.app.state.leaderboard_service
    stats = service.get_leaderboard_stats(period=period)
    entries = service.get_leaderboard(period=period, sort_by=sort_by, limit=limit, offset=offset)
    return LeaderboardResponse(
        stats=stats,
        entries=entries,
        period=period,
        sortBy=sort_by,
        limit=limit,
        offset=offset,
        hasMore=len(entries) == limit,
    )


@router.get("/leaderboard/user/{username}", response_model=LeaderboardEntry, operation_id="getUserRank")
def get_user_rank(
    username: str,
    request: Request,
    period: Annotated[str, Query(pattern="^(all|month|this_month|week|custom)$")] = "all",
    sort_by: Annotated[str, Query(alias="sortBy", pattern="^(tokens|cost)$")] = "tokens",
    from_date: Annotated[date | None, Query(alias="from")] = None,
    to_date: Annotated[date | None, Query(alias="to")] = None,
) -> LeaderboardEntry:
    if not GITHUB_USERNAME_PATTERN.fullmatch(username):
        raise HTTPException(status_code=400, detail="Invalid username format")
    custom_dates = period == "custom" and from_date is not None and to_date is not None and from_date <= to_date
    if period == "custom" and not custom_dates:
        period = "all"
        from_date = None
        to_date = None
    service = request.app.state.leaderboard_service
    rank = service.get_user_rank(
        username,
        period=period,
        sort_by=sort_by,
        period_start=from_date if custom_dates else None,
        period_end=to_date if custom_dates else None,
    )
    if rank is None:
        raise HTTPException(status_code=404, detail="User not found or has no submissions")
    entries = service.get_leaderboard(
        period=period,
        sort_by=sort_by,
        limit=1,
        offset=rank - 1,
        period_start=from_date if custom_dates else None,
        period_end=to_date if custom_dates else None,
    )
    if not entries:
        raise HTTPException(status_code=404, detail="User not found or has no submissions")
    return entries[0]


@router.get("/users/{username}", response_model=UserProfileResponse, operation_id="getUserProfile")
def get_user_profile(
    username: str,
    request: Request,
    period: Annotated[str, Query(pattern="^(all|month|this_month|week)$")] = "all",
) -> UserProfileResponse:
    service = request.app.state.user_profile_service
    profile = service.get_user_profile(username, period=period)
    if profile is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="User not found")
    contributions = [
        ProfileContribution(date=day, tokens=tokens, cost=cost, messages=messages)
        for day, tokens, cost, messages in service.get_user_contributions(username, period=period)
    ]
    return UserProfileResponse(
        profile=profile,
        contributions=contributions,
        tokenMix=service.get_user_token_mix(username, period=period),
        usage=service.get_user_usage_over_time(username, period=period),
        devices=service.get_user_devices(username, period=period),
        period=period,
    )
