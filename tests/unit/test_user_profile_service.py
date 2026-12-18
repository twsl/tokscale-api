from datetime import date, datetime, timedelta
from pathlib import Path

from tokscale_api.core import TokenStore, UserIdentity
from tokscale_api.core.database import database_session_factory, init_database
from tokscale_api.core.submission_service import SubmissionStore
from tokscale_api.models.requests import (
    DailyContribution,
    DailyTotals,
    DataSummary,
    DateRange,
    ExportMeta,
    SourceContribution,
    SubmitDevice,
    TokenBreakdown,
    TokenContributionData,
)
from tokscale_api.models.responses import SubmitResponse, UsageOverTime
from tokscale_api.services.user_profile_service import UserProfileService
from tokscale_api.ui.pages.user_profile_dashboard import _usage_chart_options


def test_user_devices_filters_daily_totals_by_period(tmp_path: Path) -> None:
    session_factory = database_session_factory(f"sqlite:///{tmp_path / 'test.db'}")
    init_database(session_factory)
    submission_store = SubmissionStore(session_factory)
    today = date.today()
    payload = _payload(
        [
            _daily(today - timedelta(days=20), tokens=100, cost=1.0),
            _daily(today - timedelta(days=1), tokens=25, cost=0.25),
        ]
    )
    submission_store.add(UserIdentity(username="alice"), payload, SubmitResponse(submission_id="submission-1"))
    service = UserProfileService(submission_store, TokenStore())

    devices = service.get_user_devices("alice", period="week")

    assert len(devices) == 1
    assert devices[0].total_tokens == 25
    assert devices[0].total_cost == 0.25
    assert devices[0].submission_count == 1
    assert devices[0].active_days == 1


def test_configured_user_has_empty_profile_without_submissions(tmp_path: Path) -> None:
    session_factory = database_session_factory(f"sqlite:///{tmp_path / 'test.db'}")
    init_database(session_factory)
    submission_store = SubmissionStore(session_factory)
    token_store = TokenStore(session_factory)
    token_store.add("tt_alice", UserIdentity(username="alice", avatar_url="https://example.com/alice.png"))
    service = UserProfileService(submission_store, token_store)

    profile = service.get_user_profile("alice")

    assert profile is not None
    assert profile.username == "alice"
    assert profile.avatar_url == "https://example.com/alice.png"
    assert profile.total_tokens == 0
    assert profile.submission_count == 0
    assert service.get_user_profile("unknown") is None


def test_profile_period_ranges() -> None:
    today = date.today()

    assert UserProfileService._parse_period("week") == (today - timedelta(days=6), today)
    assert UserProfileService._parse_period("month") == (today - timedelta(days=29), today)
    assert UserProfileService._parse_period("this_month") == (today.replace(day=1), today)
    last_month_end = today.replace(day=1) - timedelta(days=1)
    assert UserProfileService._parse_period("last-month") == (
        last_month_end.replace(day=1),
        last_month_end,
    )
    assert UserProfileService._parse_period("custom:2026-01-10:2026-02-20") == (
        date(2026, 1, 10),
        date(2026, 2, 20),
    )


def test_usage_chart_fills_selected_period_dates() -> None:
    today = date.today()
    usage_data = [
        UsageOverTime(
            date=today,
            total_tokens=40,
            total_cost=0.25,
            by_model={"model-a": 40},
            by_model_cost={"model-a": 0.25},
        )
    ]

    week_options = _usage_chart_options(
        usage_data,
        "tokens",
        7,
        False,
        "All",
        today - timedelta(days=6),
        today,
    )
    month_options = _usage_chart_options(
        usage_data,
        "tokens",
        30,
        False,
        "All",
        today - timedelta(days=29),
        today,
    )

    assert len(week_options["series"][0]["data"]) == 7
    assert len(month_options["series"][0]["data"]) == 30
    assert week_options["series"][0]["data"][-1][1] == 5.714285714285714
    assert month_options["series"][0]["data"][-1][1] == 1.3333333333333333


def test_usage_chart_colors_match_provider_agent() -> None:
    today = date.today()
    usage_data = [
        UsageOverTime(
            date=today,
            total_tokens=40,
            total_cost=0.25,
            by_model={"claude-sonnet": 40},
            by_model_cost={"claude-sonnet": 0.25},
            by_provider_model={"claude": {"claude-sonnet": 40}},
            by_provider_model_cost={"claude": {"claude-sonnet": 0.25}},
        )
    ]

    options = _usage_chart_options(usage_data, "tokens", 1, False, "All")

    assert options["series"][0]["itemStyle"]["color"] == "#fb923c"


def test_usage_chart_uses_only_actual_dates() -> None:
    today = date.today()
    usage_data = [
        UsageOverTime(
            date=today - timedelta(days=29),
            total_tokens=100,
            total_cost=1.0,
            by_model={"model-a": 100},
            by_model_cost={"model-a": 1.0},
        ),
        UsageOverTime(
            date=today,
            total_tokens=40,
            total_cost=0.25,
            by_model={"model-a": 40},
            by_model_cost={"model-a": 0.25},
        ),
    ]

    options = _usage_chart_options(usage_data, "tokens", 1, False, "All")

    assert options["xAxis"]["type"] == "time"
    series_data = options["series"][0]["data"]
    assert len(series_data) == 30
    assert series_data[0] == [(today - timedelta(days=29)).isoformat(), 100.0]
    assert all(value[1] == 0.0 for value in series_data[1:-1])
    assert series_data[-1] == [today.isoformat(), 40.0]
    assert options["series"][0]["smooth"] == 0.35


def test_usage_over_time_includes_cost_provider_and_day_details(tmp_path: Path) -> None:
    session_factory = database_session_factory(f"sqlite:///{tmp_path / 'test.db'}")
    init_database(session_factory)
    submission_store = SubmissionStore(session_factory)
    today = date.today()
    daily = DailyContribution(
        date=today,
        totals=DailyTotals(tokens=40, cost=0.25, messages=2),
        intensity=1,
        token_breakdown=TokenBreakdown(input=25, output=15, cache_read=0, cache_write=0, reasoning=0),
        clients=[
            SourceContribution(
                client="claude",
                model_id="claude-sonnet",
                tokens=TokenBreakdown(input=25, output=15, cache_read=0, cache_write=0, reasoning=0),
                cost=0.25,
                messages=2,
            )
        ],
    )
    submission_store.add(
        UserIdentity(username="alice"),
        _payload([daily]),
        SubmitResponse(submission_id="submission-1"),
    )
    service = UserProfileService(submission_store, TokenStore())

    usage = service.get_user_usage_over_time("alice")
    details = service.get_user_daily_details("alice", today)

    assert usage[0].total_cost == 0.25
    assert usage[0].by_model_cost == {"claude-sonnet": 0.25}
    assert usage[0].by_provider_model == {"claude": {"claude-sonnet": 40}}
    assert len(details) == 1
    assert details[0].totals.messages == 2


def _payload(contributions: list[DailyContribution]) -> TokenContributionData:
    return TokenContributionData(
        meta=ExportMeta(
            generated_at=datetime.now(),
            version="test",
            date_range=DateRange(start=contributions[0].date, end=contributions[-1].date),
        ),
        summary=DataSummary(
            total_tokens=sum(daily.totals.tokens for daily in contributions),
            total_cost=sum(daily.totals.cost for daily in contributions),
            total_days=len(contributions),
            active_days=len(contributions),
            average_per_day=0.0,
            max_cost_in_single_day=max(daily.totals.cost for daily in contributions),
            clients=[],
            models=[],
        ),
        years=[],
        contributions=contributions,
        device=SubmitDevice(id="device-1", name="Laptop"),
    )


def _daily(day: date, tokens: int, cost: float) -> DailyContribution:
    return DailyContribution(
        date=day,
        totals=DailyTotals(tokens=tokens, cost=cost, messages=1),
        intensity=1,
        token_breakdown=TokenBreakdown(
            input=tokens,
            output=0,
            cache_read=0,
            cache_write=0,
            reasoning=0,
        ),
        clients=[],
    )
