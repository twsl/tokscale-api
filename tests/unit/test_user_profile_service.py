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
from tokscale_api.models.responses import SubmitResponse
from tokscale_api.services.user_profile_service import UserProfileService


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
