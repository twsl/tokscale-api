from datetime import date, datetime, timedelta

from tokscale_api.core.database import database_session_factory, init_database
from tokscale_api.core.submission_service import SubmissionStore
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

    assert [entry.username for entry in model_entries] == ["claude-sonnet", "gpt-5"]
    assert [entry.username for entry in agent_entries] == ["claude", "codex"]
    assert model_totals == {"claude-sonnet": 0.4, "gpt-5": 0.1}
    assert len(daily_models) == 2
    assert group_entries[0].username == "Engineering"
    assert group_entries[0].total_cost == 0.5
    assert service.get_dimension_leaderboard("groups", group_members={}) == []
    assert service.get_usage_summary(metric="cost", dimension="group", group_members={}) == ({}, [])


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
