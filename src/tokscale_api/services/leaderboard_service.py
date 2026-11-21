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

    def get_usage_summary(
        self,
        period: str = "all",
        metric: str = "tokens",
        dimension: str = "model",
        group_members: dict[str, set[str]] | None = None,
    ) -> tuple[dict[str, int | float], list[tuple[date, dict[str, int | float]]]]:
        period_start, period_end = self._parse_period(period)
        totals: dict[str, int | float] = defaultdict(float if metric == "cost" else int)
        daily_totals: dict[date, dict[str, int | float]] = defaultdict(
            lambda: defaultdict(float if metric == "cost" else int)
        )

        if dimension == "group":
            if group_members:
                for group_name, usernames in group_members.items():
                    for username in usernames:
                        for payload in self._submission_store.get_user_payloads(username):
                            for daily in payload.contributions:
                                if period_start and daily.date < period_start:
                                    continue
                                if period_end and daily.date > period_end:
                                    continue
                                value = daily.totals.cost if metric == "cost" else daily.totals.tokens
                                totals[group_name] += value
                                daily_totals[daily.date][group_name] += value
            return dict(totals), [(day, dict(values)) for day, values in sorted(daily_totals.items())]

        key_field = "client" if dimension == "agent" else "model_id"
        for payload in self._submission_store.get_all_payloads():
            for daily in payload.contributions:
                if period_start and daily.date < period_start:
                    continue
                if period_end and daily.date > period_end:
                    continue
                for source in daily.clients:
                    key = getattr(source, key_field)
                    if metric == "cost":
                        value = source.cost
                    else:
                        value = (
                            source.tokens.input
                            + source.tokens.output
                            + source.tokens.cache_read
                            + source.tokens.cache_write
                            + source.tokens.reasoning
                        )
                    totals[key] += value
                    daily_totals[daily.date][key] += value
        return dict(totals), [(day, dict(values)) for day, values in sorted(daily_totals.items())]

    def get_dimension_leaderboard(
        self,
        dimension: str,
        period: str = "all",
        sort_by: str = "tokens",
        limit: int = 50,
        offset: int = 0,
        group_members: dict[str, set[str]] | None = None,
    ) -> list[LeaderboardEntry]:
        period_start, period_end = self._parse_period(period)
        totals: dict[str, list[int | float]] = {}

        if dimension == "users":
            return self.get_leaderboard(period=period, sort_by=sort_by, limit=limit, offset=offset)

        if dimension == "groups":
            if group_members:
                for group_name, usernames in group_members.items():
                    total_tokens = 0
                    total_cost = 0.0
                    for username in usernames:
                        for payload in self._submission_store.get_user_payloads(username):
                            for daily in payload.contributions:
                                if period_start and daily.date < period_start:
                                    continue
                                if period_end and daily.date > period_end:
                                    continue
                                total_tokens += daily.totals.tokens
                                total_cost += daily.totals.cost
                    totals[group_name] = [total_tokens, total_cost]
        else:
            key_field = "client" if dimension == "agents" else "model_id"
            for payload in self._submission_store.get_all_payloads():
                for daily in payload.contributions:
                    if period_start and daily.date < period_start:
                        continue
                    if period_end and daily.date > period_end:
                        continue
                    for source in daily.clients:
                        key = getattr(source, key_field)
                        total = totals.setdefault(key, [0, 0.0])
                        total[0] += (
                            source.tokens.input
                            + source.tokens.output
                            + source.tokens.cache_read
                            + source.tokens.cache_write
                            + source.tokens.reasoning
                        )
                        total[1] += source.cost

        ranked = sorted(
            totals.items(),
            key=lambda item: (
                -(item[1][1] if sort_by == "cost" else item[1][0]),
                -(item[1][0] if sort_by == "cost" else item[1][1]),
                item[0].casefold(),
                item[0],
            ),
        )
        entries = []
        previous_total: int | float | None = None
        current_rank = 0
        for position, (name, values) in enumerate(ranked, start=1):
            primary_total = values[1] if sort_by == "cost" else values[0]
            if period != "all" or position == 1 or primary_total != previous_total:
                current_rank = position
            previous_total = primary_total
            if position <= offset or position > offset + limit:
                continue
            entries.append(
                LeaderboardEntry(
                    rank=current_rank,
                    username=name,
                    user_id=name,
                    display_name=name,
                    total_tokens=int(values[0]),
                    total_cost=float(values[1]),
                )
            )
        return entries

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
