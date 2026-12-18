from datetime import UTC, date, datetime, timedelta, tzinfo
from typing import Self

import pytest

from tokscale_api.core.database import database_session_factory, init_database
from tokscale_api.core.submission_service import SubmissionService, SubmissionStore
from tokscale_api.core.token_store import TokenStore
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
from tokscale_api.models.user_identity import UserIdentity
from tokscale_api.services.leaderboard_service import LeaderboardService
from tokscale_api.ui.pages.leaderboard import _should_show_chart_symbols


@pytest.mark.parametrize(
    ("daily_usage", "expected"),
    [
        ([(date.today(), {"copilot": 40})], True),
        ([(date.today(), {"copilot": 40}), (date.today() + timedelta(days=1), {"copilot": 50})], False),
        ([], False),
    ],
)
def test_leaderboard_chart_symbols_match_datapoint_count(daily_usage, expected) -> None:
    assert _should_show_chart_symbols(daily_usage) is expected


def test_periods_match_upstream_ranges() -> None:
    today = datetime.now(UTC).date()

    month_start, month_end = LeaderboardService._parse_period("month")
    this_month_start, this_month_end = LeaderboardService._parse_period("this_month")

    assert month_start == today.replace(day=1)
    assert month_end == today
    assert this_month_start == today.replace(day=1)
    assert this_month_end == today


def test_calendar_month_period_boundaries(monkeypatch: pytest.MonkeyPatch) -> None:
    from tokscale_api.services import leaderboard_service

    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz: tzinfo | None = None) -> Self:
            return cls(2026, 11, 18, tzinfo=tz)

    monkeypatch.setattr(leaderboard_service, "datetime", FixedDateTime)

    assert leaderboard_service.LeaderboardService._parse_period("month") == (
        date(2026, 11, 1),
        date(2026, 11, 18),
    )
    assert leaderboard_service.LeaderboardService._parse_period("this_month") == (
        date(2026, 11, 1),
        date(2026, 11, 18),
    )
    assert leaderboard_service.LeaderboardService._parse_period("last-month") == (
        date(2026, 10, 1),
        date(2026, 10, 31),
    )


def test_idempotent_submission_persists_metrics_between_services(tmp_path) -> None:
    session_factory = database_session_factory(f"sqlite:///{tmp_path / 'submission-metrics.db'}")
    init_database(session_factory)
    store = SubmissionStore(session_factory)
    payload = _payload(date(2026, 11, 18), "copilot", "claude-sonnet", 40, 0.4)
    user = UserIdentity(username="alice")

    first = SubmissionService(store).submit(user, payload)
    repeated = SubmissionService(store).submit(user, payload)

    assert repeated == first
    assert repeated.metrics is not None
    assert repeated.metrics.total_tokens == 40
    assert repeated.metrics.total_cost == 0.4


def test_daily_usage_keeps_models_separate(tmp_path) -> None:
    session_factory = database_session_factory(f"sqlite:///{tmp_path / 'separate-models.db'}")
    init_database(session_factory)
    submission_store = SubmissionStore(session_factory)
    today = date.today()
    timestamp_payload = _payload(today, "copilot", "model-a", 30, 0.3)
    timestamp_payload.contributions[0].timestamp_ms = int(
        datetime(today.year, today.month, today.day, 14, tzinfo=UTC).timestamp() * 1000
    )
    submission_store.add(
        UserIdentity(username="alice"),
        timestamp_payload,
        SubmitResponse(submission_id="model-a-submission"),
    )
    payload = _payload(today, "copilot", "model-b", 20, 0.2)
    payload.device = None
    submission_store.add(
        UserIdentity(username="bob"),
        payload,
        SubmitResponse(submission_id="model-b-submission"),
    )

    service = LeaderboardService(submission_store, TokenStore())
    totals, daily_usage = service.get_usage_summary(
        period="custom",
        metric="tokens",
        dimension="model",
        period_start=today,
        period_end=today,
    )

    assert totals == {"model-a": 30, "model-b": 20}
    assert len(daily_usage) == 1
    assert sum(values.get("model-a", 0) for _, values in daily_usage) == 30
    assert sum(values.get("model-b", 0) for _, values in daily_usage) == 20
    assert daily_usage[0][1]["model-a"] == 30


def test_lifetime_model_agent_and_group_totals_match_usage(tmp_path) -> None:
    session_factory = database_session_factory(f"sqlite:///{tmp_path / 'lifetime.db'}")
    init_database(session_factory)
    submission_store = SubmissionStore(session_factory)
    token_store = TokenStore(session_factory)
    today = date.today()

    submission_store.add(
        UserIdentity(username="alice", groups=("acme", "acme/platform")),
        _payload(today, "copilot", "claude-sonnet", 40, 0.4),
        SubmitResponse(submission_id="lifetime-alice"),
    )
    token_store.issue(UserIdentity(username="alice", groups=("acme", "acme/platform")))

    service = LeaderboardService(submission_store, token_store)

    model_entries = service.get_dimension_leaderboard("models", period="all")
    model_totals, model_daily = service.get_usage_summary(period="all", metric="tokens", dimension="model")
    agent_entries = service.get_dimension_leaderboard("agents", period="all")
    agent_totals, agent_daily = service.get_usage_summary(period="all", metric="tokens", dimension="agent")
    memberships = service.get_group_memberships()
    group_entries = service.get_dimension_leaderboard("groups", period="all", group_members=memberships)
    group_totals, group_daily = service.get_usage_summary(
        period="all", metric="tokens", dimension="group", group_members=memberships
    )

    assert {entry.username: entry.total_tokens for entry in model_entries} == {"claude-sonnet": 40}
    assert model_totals == {"claude-sonnet": 40}
    assert sum(values.get("claude-sonnet", 0) for _, values in model_daily) == 40
    assert {entry.username: entry.total_tokens for entry in agent_entries} == {"copilot": 40}
    assert agent_totals == {"copilot": 40}
    assert sum(values.get("copilot", 0) for _, values in agent_daily) == 40
    assert {entry.username: entry.total_tokens for entry in group_entries} == {
        "acme": 40,
        "acme/platform": 40,
    }
    assert group_totals == {"acme": 40, "acme/platform": 40}
    assert sum(values.get("acme", 0) for _, values in group_daily) == 40
    assert sum(values.get("acme/platform", 0) for _, values in group_daily) == 40


def test_resolved_groups_count_user_data_for_each_membership(tmp_path) -> None:
    session_factory = database_session_factory(f"sqlite:///{tmp_path / 'groups.db'}")
    init_database(session_factory)
    submission_store = SubmissionStore(session_factory)
    token_store = TokenStore(session_factory)
    today = date.today()

    submission_store.add(
        UserIdentity(username="alice", groups=("acme", "acme/platform", "acme/security")),
        _payload(today, "copilot", "claude-sonnet", 40, 0.4),
        SubmitResponse(submission_id="alice-submission"),
    )
    submission_store.add(
        UserIdentity(username="bob", groups=("acme", "acme/platform")),
        _payload(today, "codex", "gpt-5", 10, 0.1),
        SubmitResponse(submission_id="bob-submission"),
    )
    token_store.issue(UserIdentity(username="alice", groups=("acme", "acme/platform", "acme/security")))
    token_store.issue(UserIdentity(username="bob", groups=("acme", "acme/platform")))

    service = LeaderboardService(submission_store, token_store)
    memberships = service.get_group_memberships()
    entries = service.get_dimension_leaderboard(
        "groups",
        period="all",
        period_start=None,
        period_end=None,
        group_members=memberships,
    )
    totals, daily_usage = service.get_usage_summary(
        period="all",
        period_start=None,
        period_end=None,
        metric="tokens",
        dimension="group",
        group_members=memberships,
    )

    assert memberships["acme"] == {"alice", "bob"}
    assert memberships["acme/platform"] == {"alice", "bob"}
    assert memberships["acme/security"] == {"alice"}
    assert {entry.username: entry.total_tokens for entry in entries} == {
        "acme": 50,
        "acme/platform": 50,
        "acme/security": 40,
    }
    assert totals == {"acme": 50, "acme/platform": 50, "acme/security": 40}
    assert daily_usage == [(today, {"acme": 50, "acme/platform": 50, "acme/security": 40})]


def test_cost_usage_and_dimension_leaderboards(tmp_path) -> None:
    session_factory = database_session_factory(f"sqlite:///{tmp_path / 'leaderboard.db'}")
    init_database(session_factory)
    submission_store = SubmissionStore(session_factory)
    today = date.today()

    submission_store.add(
        UserIdentity(username="alice"),
        _payload(today, "claude", "claude-sonnet", 40, 0.4),
        SubmitResponse(submission_id="alice-submission"),
    )
    submission_store.add(
        UserIdentity(username="bob"),
        _payload(today - timedelta(days=1), "codex", "gpt-5", 10, 0.1),
        SubmitResponse(submission_id="bob-submission"),
    )
    service = LeaderboardService(submission_store, TokenStore())

    model_entries = service.get_dimension_leaderboard("models", sort_by="cost")
    agent_entries = service.get_dimension_leaderboard("agents", sort_by="tokens")
    group_entries = service.get_dimension_leaderboard(
        "groups",
        sort_by="cost",
        group_members={"Engineering": {"alice", "bob"}},
    )
    model_totals, daily_models = service.get_usage_summary(metric="cost", dimension="model")
    alice_model_entries = service.get_dimension_leaderboard("models", sort_by="cost", usernames={"alice"})
    alice_agent_entries = service.get_dimension_leaderboard("agents", sort_by="tokens", usernames={"alice"})
    alice_model_totals, alice_daily_models = service.get_usage_summary(
        metric="cost", dimension="model", usernames={"alice"}
    )

    assert [entry.username for entry in model_entries] == ["claude-sonnet", "gpt-5"]
    assert [entry.username for entry in agent_entries] == ["claude", "codex"]
    assert model_totals == {"claude-sonnet": 0.4, "gpt-5": 0.1}
    assert [entry.username for entry in alice_model_entries] == ["claude-sonnet"]
    assert [entry.username for entry in alice_agent_entries] == ["claude"]
    assert alice_model_totals == {"claude-sonnet": 0.4}
    assert sum(values.get("claude-sonnet", 0) for _, values in alice_daily_models) == 0.4
    assert len(daily_models) == 2
    assert sum(values.get("claude-sonnet", 0) for _, values in daily_models) == 0.4
    assert sum(values.get("gpt-5", 0) for _, values in daily_models) == 0.1

    two_day_totals, two_day_usage = service.get_usage_summary(
        period="custom",
        metric="cost",
        dimension="model",
        period_start=today - timedelta(days=1),
        period_end=today,
    )
    assert sum(two_day_totals.values()) == 0.5
    assert sum(values.get("claude-sonnet", 0) for _, values in two_day_usage) == 0.4
    assert len(two_day_usage) == 2
    assert two_day_usage[0][0] == today - timedelta(days=1)
    assert two_day_usage[-1][0] == today

    custom_entries = service.get_dimension_leaderboard(
        "models",
        period="custom",
        period_start=today,
        period_end=today,
    )
    custom_totals, custom_daily = service.get_usage_summary(
        period="custom",
        metric="cost",
        dimension="model",
        period_start=today,
        period_end=today,
    )
    assert [entry.username for entry in custom_entries] == ["claude-sonnet"]
    assert custom_totals == {"claude-sonnet": 0.4}
    assert len(custom_daily) == 1

    assert group_entries[0].username == "Engineering"
    assert group_entries[0].total_cost == 0.5
    assert service.get_dimension_leaderboard("groups", group_members={}) == []
    empty_totals, empty_usage = service.get_usage_summary(metric="cost", dimension="group", group_members={})
    assert empty_totals == {}
    assert len(empty_usage) == 0
    assert all(values == {} for _, values in empty_usage)


def _payload(
    contribution_date: date,
    client: str,
    model_id: str,
    tokens: int,
    cost: float,
) -> TokenContributionData:
    return TokenContributionData(
        meta=ExportMeta(
            generated_at=datetime.now(),
            version="test",
            date_range=DateRange(start=contribution_date, end=contribution_date),
        ),
        summary=DataSummary(
            total_tokens=tokens,
            total_cost=cost,
            total_days=1,
            active_days=1,
            average_per_day=0.0,
            max_cost_in_single_day=cost,
            clients=[],
            models=[],
        ),
        years=[],
        contributions=[
            DailyContribution(
                date=contribution_date,
                totals=DailyTotals(tokens=tokens, cost=cost, messages=1),
                intensity=1,
                token_breakdown=TokenBreakdown(
                    input=tokens,
                    output=0,
                    cache_read=0,
                    cache_write=0,
                    reasoning=0,
                ),
                clients=[
                    SourceContribution(
                        client=client,
                        model_id=model_id,
                        tokens=TokenBreakdown(
                            input=tokens,
                            output=0,
                            cache_read=0,
                            cache_write=0,
                            reasoning=0,
                        ),
                        cost=cost,
                        messages=1,
                    )
                ],
            )
        ],
        device=SubmitDevice(id="device-1", name="Laptop"),
    )
