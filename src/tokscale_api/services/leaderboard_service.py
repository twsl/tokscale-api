from collections import defaultdict
from datetime import UTC, date, datetime, timedelta

from tokscale_api.core.submission_service import SubmissionStore, UserAggregate
from tokscale_api.core.token_store import TokenStore
from tokscale_api.models.responses import LeaderboardEntry, LeaderboardStats


class LeaderboardService:
    def __init__(self, submission_store: SubmissionStore, token_store: TokenStore) -> None:
        self._submission_store = submission_store
        self._token_store = token_store

    def get_leaderboard(
        self,
        period: str = "all",
        sort_by: str = "tokens",
        limit: int = 50,
        offset: int = 0,
        period_start: date | None = None,
        period_end: date | None = None,
    ) -> list[LeaderboardEntry]:
        if period_start is None and period_end is None:
            period_start, period_end = self._parse_period(period)
        aggregates = self._ordered_aggregates(period_start, period_end, sort_by)
        entries = []
        previous_total: int | float | None = None
        current_rank = 0
        for position, agg in enumerate(aggregates, start=1):
            primary_total = agg.total_cost if sort_by == "cost" else agg.total_tokens
            if period != "all" or position == 1 or primary_total != previous_total:
                current_rank = position
            previous_total = primary_total
            if position <= offset or position > offset + limit:
                continue
            user = self._token_store.get_by_username(agg.username)
            entries.append(
                LeaderboardEntry(
                    rank=current_rank,
                    username=agg.username,
                    user_id=agg.username,
                    display_name=user.display_name if user else None,
                    avatar_url=user.avatar_url if user else None,
                    total_tokens=agg.total_tokens,
                    total_cost=agg.total_cost,
                    submission_count=agg.submission_count,
                )
            )
        return entries

    def get_leaderboard_stats(
        self, period: str = "all", period_start: date | None = None, period_end: date | None = None
    ) -> LeaderboardStats:
        if period_start is None and period_end is None:
            period_start, period_end = self._parse_period(period)
        aggregates = self._submission_store.get_leaderboard_data(period_start, period_end)
        return LeaderboardStats(
            ranked_users=len(aggregates),
            total_tokens=sum(agg.total_tokens for agg in aggregates),
            total_cost=sum(agg.total_cost for agg in aggregates),
        )

    def get_user_rank(
        self,
        username: str,
        period: str = "all",
        sort_by: str = "tokens",
        period_start: date | None = None,
        period_end: date | None = None,
    ) -> int | None:
        if period_start is None and period_end is None:
            period_start, period_end = self._parse_period(period)
        aggregates = self._ordered_aggregates(period_start, period_end, sort_by)
        previous_total: int | float | None = None
        current_rank = 0
        for position, agg in enumerate(aggregates, start=1):
            primary_total = agg.total_cost if sort_by == "cost" else agg.total_tokens
            if period != "all" or position == 1 or primary_total != previous_total:
                current_rank = position
            previous_total = primary_total
            if agg.username == username:
                return current_rank
        return None

    def _ordered_aggregates(
        self,
        period_start: date | None,
        period_end: date | None,
        sort_by: str,
    ) -> list[UserAggregate]:
        return sorted(
            self._submission_store.get_leaderboard_data(period_start, period_end, sort_by),
            key=lambda aggregate: (
                -(aggregate.total_cost if sort_by == "cost" else aggregate.total_tokens),
                -(aggregate.total_tokens if sort_by == "cost" else aggregate.total_cost),
                aggregate.username.casefold(),
                aggregate.username,
            ),
        )

    def get_usage_summary(self, period: str = "all") -> tuple[dict[str, int], list[tuple[date, dict[str, int]]]]:
        period_start, period_end = self._parse_period(period)
        model_totals: dict[str, int] = defaultdict(int)
        daily_models: dict[date, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for payload in self._submission_store.get_all_payloads():
            for daily in payload.contributions:
                if period_start and daily.date < period_start:
                    continue
                if period_end and daily.date > period_end:
                    continue
                for source in daily.clients:
                    tokens = (
                        source.tokens.input
                        + source.tokens.output
                        + source.tokens.cache_read
                        + source.tokens.cache_write
                        + source.tokens.reasoning
                    )
                    model_totals[source.model_id] += tokens
                    daily_models[daily.date][source.model_id] += tokens
        return dict(model_totals), [(day, dict(models)) for day, models in sorted(daily_models.items())]

    @staticmethod
    def _parse_period(period: str) -> tuple[date | None, date | None]:
        today = datetime.now(UTC).date()
        if period == "all":
            return None, None
        elif period in {"month", "this_month", "this-month"}:
            return today.replace(day=1), today
        elif period == "last-month":
            period_end = today.replace(day=1) - timedelta(days=1)
            return period_end.replace(day=1), period_end
        elif period == "week":
            return today - timedelta(days=6), today
        else:
            return None, None
