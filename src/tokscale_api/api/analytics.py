from calendar import monthrange
from datetime import UTC, date, datetime, timedelta
import re
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Path, Query, Request

from tokscale_api.api.dependencies import require_leaderboard_access
from tokscale_api.models.responses import (
    FrontendLeaderboardResponse,
    LeaderboardEntry,
    ProfileContribution,
    PublicProfileResponse,
)

router = APIRouter(prefix="/api", tags=["Analytics"])
GITHUB_USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
LEADERBOARD_PERIOD_PATTERN = r"^(all|month|last-month|this_month|week|custom)$"
PROFILE_PERIOD_PATTERN = r"^(all|month|week|this-month|last-month)$"
SORT_BY_PATTERN = r"^(tokens|cost)$"
DATE_PATTERN = r"^\d{4}-\d{2}-\d{2}$"
SEARCH_DIRECTIVE_PATTERN = re.compile(r"\b(client|model):([\w.:\-/]+)", re.IGNORECASE)


def _profile_period_range(period: str, today: date) -> tuple[date | None, date | None]:
    if period == "month":
        return today - timedelta(days=29), today
    if period == "week":
        return today - timedelta(days=6), today
    if period == "this-month":
        return today.replace(day=1), today
    if period == "last-month":
        period_end = today.replace(day=1) - timedelta(days=1)
        return period_end.replace(day=1), period_end
    return None, None


def _profile_chart_range(
    today: date, dates: list[date], period_range: tuple[date | None, date | None]
) -> dict[str, date]:
    start, end = period_range
    if start is not None and end is not None:
        return {"start": start, "end": end}
    chart_end = max([today, *dates])
    target_year = chart_end.year - 1
    chart_start = date(target_year, chart_end.month, min(chart_end.day, monthrange(target_year, chart_end.month)[1]))
    return {"start": chart_start, "end": chart_end}


def _calculate_intensity(tokens: int, max_tokens: int) -> int:
    if tokens == 0 or max_tokens == 0:
        return 0
    ratio = tokens / max_tokens
    if ratio >= 0.75:
        return 4
    if ratio >= 0.5:
        return 3
    if ratio >= 0.25:
        return 2
    return 1


def _parse_leaderboard_search(search: str) -> tuple[str, list[str], list[str]]:
    clients: list[str] = []
    models: list[str] = []

    def remove_directive(match: re.Match[str]) -> str:
        value = match.group(2).casefold().rstrip(".,;)")
        if match.group(1).casefold() == "client" and value:
            clients.append(value)
        elif value:
            models.append(value)
        return ""

    text = SEARCH_DIRECTIVE_PATTERN.sub(remove_directive, search)
    return " ".join(text.split()).casefold(), clients, models


@router.get("/leaderboard", response_model=FrontendLeaderboardResponse, operation_id="getLeaderboard")
def get_leaderboard(
    request: Request,
    period: Annotated[str, Query(pattern=LEADERBOARD_PERIOD_PATTERN)] = "all",
    sort_by: Annotated[str, Query(alias="sortBy", pattern=SORT_BY_PATTERN)] = "tokens",
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    search: str = "",
    from_date: Annotated[str | None, Query(alias="from", pattern=DATE_PATTERN)] = None,
    to_date: Annotated[str | None, Query(alias="to", pattern=DATE_PATTERN)] = None,
    offset: Annotated[int | None, Query(ge=0)] = None,
) -> FrontendLeaderboardResponse:
    require_leaderboard_access(request)
    period_start = period_end = None
    if period == "last-month":
        first_this_month = datetime.now(UTC).date().replace(day=1)
        period_end = first_this_month - timedelta(days=1)
        period_start = period_end.replace(day=1)
    elif period == "custom":
        try:
            period_start = date.fromisoformat(from_date or "")
            period_end = date.fromisoformat(to_date or "")
        except ValueError:
            period_start = period_end = None
        if period_start is None or period_end is None or period_start > period_end:
            period = "all"
            period_start = period_end = None

    requested_offset = offset if offset is not None else (page - 1) * limit
    service = request.app.state.leaderboard_service
    stats = service.get_leaderboard_stats(period=period, period_start=period_start, period_end=period_end)
    entries = service.get_leaderboard(
        period=period,
        sort_by=sort_by,
        limit=1_000_000,
        offset=0,
        period_start=period_start,
        period_end=period_end,
    )
    search_value, search_clients, search_models = _parse_leaderboard_search(search)
    filtered_entries = []
    for entry in entries:
        if search_value and not any(
            search_value in value.casefold() for value in (entry.username, entry.display_name or "")
        ):
            continue
        if search_clients or search_models:
            sources = [
                source
                for payload in request.app.state.submission_store.get_user_payloads(entry.username)
                for contribution in payload.contributions
                for source in contribution.clients
            ]
            if search_clients and search_models:
                matches_directives = any(
                    any(term in source.client.casefold() for term in search_clients)
                    and any(term in source.model_id.casefold() for term in search_models)
                    for source in sources
                )
            elif search_clients:
                matches_directives = any(
                    any(term in source.client.casefold() for term in search_clients) for source in sources
                )
            else:
                matches_directives = any(
                    any(term in source.model_id.casefold() for term in search_models) for source in sources
                )
            if not matches_directives:
                continue
        filtered_entries.append(entry)
    page_entries = filtered_entries[requested_offset : requested_offset + limit]
    users = [
        {
            "rank": entry.rank,
            "userId": entry.user_id or entry.username,
            "username": entry.username,
            "displayName": entry.display_name,
            "avatarUrl": entry.avatar_url,
            "totalTokens": entry.total_tokens,
            "totalCost": entry.total_cost,
        }
        for entry in page_entries
    ]
    total_pages = (len(filtered_entries) + limit - 1) // limit
    return FrontendLeaderboardResponse(
        users=users,
        pagination={
            "page": requested_offset // limit + 1,
            "limit": limit,
            "totalUsers": len(filtered_entries),
            "totalPages": total_pages,
            "hasNext": requested_offset + len(page_entries) < len(filtered_entries),
            "hasPrev": requested_offset > 0,
        },
        stats={
            "rankedUsers": stats.ranked_users,
            "uniqueUsers": stats.ranked_users,
            "totalTokens": stats.total_tokens,
            "totalCost": stats.total_cost,
        },
        period=period,
        sortBy=sort_by,
        entries=[
            {
                "rank": entry.rank,
                "username": entry.username,
                "avatarUrl": entry.avatar_url,
                "totalTokens": entry.total_tokens,
                "totalCost": entry.total_cost,
                "submissionCount": entry.submission_count,
            }
            for entry in page_entries
        ],
        limit=limit,
        offset=requested_offset,
        hasMore=requested_offset + len(page_entries) < len(filtered_entries),
    )


@router.get("/leaderboard/user/{username}", response_model=LeaderboardEntry, operation_id="getUserRank")
def get_user_rank(
    username: Annotated[str, Path(pattern=GITHUB_USERNAME_PATTERN.pattern)],
    request: Request,
    period: Annotated[str, Query(pattern=LEADERBOARD_PERIOD_PATTERN)] = "all",
    sort_by: Annotated[str, Query(alias="sortBy", pattern=SORT_BY_PATTERN)] = "tokens",
    from_date: Annotated[str | None, Query(alias="from", pattern=DATE_PATTERN)] = None,
    to_date: Annotated[str | None, Query(alias="to", pattern=DATE_PATTERN)] = None,
) -> LeaderboardEntry:
    require_leaderboard_access(request)
    custom_dates = False
    if period == "custom":
        try:
            parsed_from = date.fromisoformat(from_date or "")
            parsed_to = date.fromisoformat(to_date or "")
            custom_dates = parsed_from <= parsed_to
        except ValueError:
            custom_dates = False
    if period == "custom" and not custom_dates:
        period = "all"
        period_start = period_end = None
    elif period == "custom":
        period_start = parsed_from
        period_end = parsed_to
    elif period == "last-month":
        first_this_month = datetime.now(UTC).date().replace(day=1)
        period_end = first_this_month - timedelta(days=1)
        period_start = period_end.replace(day=1)
    else:
        period_start = period_end = None
    service = request.app.state.leaderboard_service
    rank = service.get_user_rank(
        username,
        period=period,
        sort_by=sort_by,
        period_start=period_start,
        period_end=period_end,
    )
    if rank is None:
        raise HTTPException(status_code=404, detail="User not found or has no submissions")
    entries = service.get_leaderboard(
        period=period,
        sort_by=sort_by,
        limit=1,
        offset=rank - 1,
        period_start=period_start,
        period_end=period_end,
    )
    if not entries:
        raise HTTPException(status_code=404, detail="User not found or has no submissions")
    return entries[0]


@router.get("/users/{username}", response_model=PublicProfileResponse, operation_id="getUserProfile")
def get_user_profile(
    username: Annotated[str, Path(pattern=GITHUB_USERNAME_PATTERN.pattern)],
    request: Request,
    period: Annotated[str, Query(pattern=PROFILE_PERIOD_PATTERN)] = "all",
) -> PublicProfileResponse:
    service = request.app.state.user_profile_service
    profile = service.get_user_profile(username, period=period)
    if profile is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="User not found")
    contributions = [
        ProfileContribution(date=day, tokens=tokens, cost=cost, messages=messages)
        for day, tokens, cost, messages in service.get_user_contributions(username, period=period)
    ]
    today = datetime.now(UTC).date()
    period_range = _profile_period_range(period, today)
    period_start, period_end = period_range

    daily_data: dict[date, dict[str, Any]] = {}
    payloads = request.app.state.submission_store.get_user_payloads(username)
    for payload in payloads:
        for daily in payload.contributions:
            if period_start is not None and daily.date < period_start:
                continue
            if period_end is not None and daily.date > period_end:
                continue
            aggregate = daily_data.setdefault(
                daily.date,
                {
                    "tokens": 0,
                    "cost": 0.0,
                    "messages": 0,
                    "timestampMs": None,
                    "tokenBreakdown": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "reasoning": 0},
                    "clients": {},
                },
            )
            aggregate["tokens"] += daily.totals.tokens
            aggregate["cost"] += daily.totals.cost
            aggregate["messages"] += daily.totals.messages
            if daily.timestamp_ms is not None:
                aggregate["timestampMs"] = min(
                    value for value in (aggregate["timestampMs"], daily.timestamp_ms) if value is not None
                )
            for output_field, input_field in (
                ("input", "input"),
                ("output", "output"),
                ("cacheRead", "cache_read"),
                ("cacheWrite", "cache_write"),
                ("reasoning", "reasoning"),
            ):
                aggregate["tokenBreakdown"][output_field] += getattr(daily.token_breakdown, input_field)
            for source in daily.clients:
                client = aggregate["clients"].setdefault(
                    source.client,
                    {
                        "tokens": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "reasoning": 0},
                        "cost": 0.0,
                        "messages": 0,
                        "models": {},
                    },
                )
                model = client["models"].setdefault(
                    source.model_id,
                    {
                        "tokens": 0,
                        "cost": 0.0,
                        "input": 0,
                        "output": 0,
                        "cacheRead": 0,
                        "cacheWrite": 0,
                        "reasoning": 0,
                        "messages": 0,
                    },
                )
                for output_field, input_field in (
                    ("input", "input"),
                    ("output", "output"),
                    ("cacheRead", "cache_read"),
                    ("cacheWrite", "cache_write"),
                    ("reasoning", "reasoning"),
                ):
                    value = getattr(source.tokens, input_field)
                    client["tokens"][output_field] += value
                    model[output_field] += value
                    if output_field != "reasoning":
                        continue
                model["tokens"] += sum(
                    getattr(source.tokens, field)
                    for field in ("input", "output", "cache_read", "cache_write", "reasoning")
                )
                model["cost"] += source.cost
                model["messages"] += source.messages
                client["cost"] += source.cost
                client["messages"] += source.messages

    graph_contributions: list[dict[str, Any]] = []
    model_totals: dict[str, dict[str, float | int]] = {}
    for contribution_date, aggregate in sorted(daily_data.items()):
        clients = []
        for client_name, client_data in aggregate["clients"].items():
            model_entries = client_data["models"]
            clients.append(
                {
                    "client": client_name,
                    "modelId": next(iter(model_entries), ""),
                    "models": model_entries,
                    "tokens": client_data["tokens"],
                    "cost": client_data["cost"],
                    "messages": client_data["messages"],
                }
            )
            for model_name, model_data in model_entries.items():
                totals = model_totals.setdefault(model_name, {"tokens": 0, "cost": 0.0})
                totals["tokens"] += model_data["tokens"]
                totals["cost"] += model_data["cost"]
        graph_contributions.append(
            {
                "date": contribution_date,
                "timestampMs": aggregate["timestampMs"],
                "totals": {"tokens": aggregate["tokens"], "cost": aggregate["cost"], "messages": aggregate["messages"]},
                "intensity": 0,
                "tokenBreakdown": aggregate["tokenBreakdown"],
                "clients": clients,
            }
        )

    total_model_cost = sum(model["cost"] for name, model in model_totals.items() if name != "<synthetic>")
    model_usage = [
        {
            "model": name,
            "tokens": values["tokens"],
            "cost": values["cost"],
            "percentage": values["cost"] / total_model_cost * 100 if total_model_cost else 0,
        }
        for name, values in sorted(model_totals.items(), key=lambda item: (-item[1]["cost"], -item[1]["tokens"]))
        if name != "<synthetic>"
    ]
    dates: list[date] = list(daily_data)
    max_tokens = max((int(aggregate["tokens"]) for aggregate in daily_data.values()), default=0)
    for contribution in graph_contributions:
        contribution["intensity"] = _calculate_intensity(int(contribution["totals"]["tokens"]), max_tokens)
    actual_date_range = {"start": min(dates), "end": max(dates)} if dates else {"start": None, "end": None}
    date_range = (
        {"start": period_start, "end": period_end}
        if period_start is not None and period_end is not None
        else actual_date_range
    )
    chart_range = _profile_chart_range(today, dates, period_range)
    token_mix = service.get_user_token_mix(username, period=period)
    identity = request.app.state.token_store.get_by_username(username)
    total_tokens = sum(int(aggregate["tokens"]) for aggregate in daily_data.values())
    total_cost = sum(float(aggregate["cost"]) for aggregate in daily_data.values())
    total_active_days = sum(aggregate["tokens"] > 0 or aggregate["cost"] > 0 for aggregate in daily_data.values())
    latest_submission = profile.last_submission_at
    rank = request.app.state.leaderboard_service.get_user_rank(
        username,
        period=period,
        period_start=period_start,
        period_end=period_end,
    )
    session_count = sum(payload.time_metrics.session_count for payload in payloads if payload.time_metrics is not None)
    return PublicProfileResponse(
        user={
            "id": username,
            "username": username,
            "displayName": identity.display_name if identity else None,
            "avatarUrl": profile.avatar_url,
            "createdAt": None,
            "rank": rank,
            "rankDateRange": date_range if period != "all" else None,
        },
        stats={
            "totalTokens": total_tokens,
            "totalCost": total_cost,
            "inputTokens": token_mix.input_tokens,
            "outputTokens": token_mix.output_tokens,
            "cacheReadTokens": token_mix.cache_read_tokens,
            "cacheWriteTokens": token_mix.cache_write_tokens,
            "reasoningTokens": token_mix.reasoning_tokens,
            "submissionCount": profile.submission_count,
            "activeDays": total_active_days,
            "sessionCount": session_count if period == "all" else 0,
        },
        dateRange=date_range,
        chartRange=chart_range,
        period=period,
        updatedAt=latest_submission,
        submissionFreshness=None,
        clients=sorted(
            {str(client["client"]) for contribution in graph_contributions for client in contribution["clients"]}
        ),
        models=sorted(model_totals),
        mcpServers=sorted({server for payload in payloads for server in (payload.mcp_servers or [])}),
        hasBackfill=any((payload.provenance or {}).get("origin") == "backfill" for payload in payloads),
        modelUsage=model_usage,
        contributions=graph_contributions,
        profile=profile,
        legacyContributions=contributions,
        tokenMix=token_mix,
        usage=service.get_user_usage_over_time(username, period=period),
        devices=service.get_user_devices(username, period=period),
    )
