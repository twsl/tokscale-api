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

    def get_group_memberships(self, manual_groups: dict[str, set[str]] | None = None) -> dict[str, set[str]]:
        memberships = {
            group_name.strip(): set(usernames)
            for group_name, usernames in (manual_groups or {}).items()
            if group_name.strip()
        }
        for identity in self._token_store.list_identities():
            for group_name in identity.groups:
                normalized = group_name.strip()
                if normalized:
                    memberships.setdefault(normalized, set()).add(identity.username)
        return memberships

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
        usernames: set[str] | None = None,
        period_start: date | None = None,
        period_end: date | None = None,
    ) -> tuple[dict[str, int | float], list[tuple[datetime, dict[str, int | float]]]]:
        if period_start is None and period_end is None:
            period_start, period_end = self._parse_period(period)
        totals: dict[str, int | float] = defaultdict(float if metric == "cost" else int)
        daily_totals: dict[date, dict[str, int | float]] = defaultdict(lambda: defaultdict(float))

        if dimension == "group":
            group_totals, group_daily_totals = self._get_group_totals(
                group_members,
                period_start,
                period_end,
            )
            for group_name, (total_tokens, total_cost) in group_totals.items():
                totals[group_name] = total_cost if metric == "cost" else total_tokens
            for day, daily_values in group_daily_totals.items():
                for group_name, (daily_tokens, daily_cost) in daily_values.items():
                    daily_totals[day][group_name] = daily_cost if metric == "cost" else daily_tokens
            daily_usage = self._fill_daily_usage(daily_totals, period_start, period_end)
            return dict(totals), daily_usage

        key_field = "client" if dimension == "agent" else "model_id"
        dimension_totals, dimension_daily_totals = self._get_dimension_totals(
            key_field,
            period_start,
            period_end,
            usernames,
        )
        for key, (total_tokens, total_cost) in dimension_totals.items():
            totals[key] = total_cost if metric == "cost" else total_tokens
        for day, daily_values in dimension_daily_totals.items():
            for key, (daily_tokens, daily_cost) in daily_values.items():
                daily_totals[day][key] = daily_cost if metric == "cost" else daily_tokens
        daily_usage = self._fill_daily_usage(daily_totals, period_start, period_end)
        return dict(totals), daily_usage

    @staticmethod
    def _fill_daily_usage(
        daily_totals: dict[date, dict[str, int | float]],
        period_start: date | None,
        period_end: date | None,
    ) -> list[tuple[date, dict[str, int | float]]]:
        if period_start is not None:
            first_day = period_start
        elif daily_totals:
            first_day = min(daily_totals)
        else:
            return []

        if period_end is not None:
            last_day = period_end
        elif daily_totals:
            last_day = max(daily_totals)
        else:
            return []

        if first_day > last_day:
            return []

        return [
            (day, dict(daily_totals.get(day, {})))
            for day in (first_day + timedelta(days=offset) for offset in range((last_day - first_day).days + 1))
        ]

    def get_dimension_leaderboard(
        self,
        dimension: str,
        period: str = "all",
        sort_by: str = "tokens",
        limit: int = 50,
        offset: int = 0,
        group_members: dict[str, set[str]] | None = None,
        usernames: set[str] | None = None,
        period_start: date | None = None,
        period_end: date | None = None,
    ) -> list[LeaderboardEntry]:
        if period_start is None and period_end is None:
            period_start, period_end = self._parse_period(period)
        totals: dict[str, list[int | float]] = {}

        if dimension == "users":
            return self.get_leaderboard(period=period, sort_by=sort_by, limit=limit, offset=offset)

        if dimension == "groups":
            group_totals, _ = self._get_group_totals(
                group_members,
                period_start,
                period_end,
            )
            totals = {
                group_name: [total_tokens, total_cost]
                for group_name, (total_tokens, total_cost) in group_totals.items()
            }
        else:
            key_field = "client" if dimension == "agents" else "model_id"
            dimension_totals, _ = self._get_dimension_totals(
                key_field,
                period_start,
                period_end,
                usernames,
            )
            totals = {key: [total_tokens, total_cost] for key, (total_tokens, total_cost) in dimension_totals.items()}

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

    def _get_dimension_totals(
        self,
        key_field: str,
        period_start: date | None,
        period_end: date | None,
        usernames: set[str] | None,
    ) -> tuple[
        dict[str, tuple[int, float]],
        dict[date, dict[str, tuple[int, float]]],
    ]:
        totals: dict[str, tuple[int, float]] = {}
        daily_totals: dict[date, dict[str, tuple[int, float]]] = defaultdict(dict)
        payloads = (
            [
                payload
                for username in sorted(usernames)
                for payload in self._submission_store.get_user_payloads(username)
            ]
            if usernames is not None
            else self._submission_store.get_all_payloads()
        )

        for payload in payloads:
            for daily in payload.contributions:
                if period_start is not None and daily.date < period_start:
                    continue
                if period_end is not None and daily.date > period_end:
                    continue
                for source in daily.clients:
                    key = getattr(source, key_field)
                    source_tokens = (
                        source.tokens.input
                        + source.tokens.output
                        + source.tokens.cache_read
                        + source.tokens.cache_write
                        + source.tokens.reasoning
                    )
                    total_tokens, total_cost = totals.get(key, (0, 0.0))
                    totals[key] = (total_tokens + source_tokens, total_cost + source.cost)
                    daily_tokens, daily_cost = daily_totals.setdefault(daily.date, {}).setdefault(
                        key,
                        (0, 0.0),
                    )
                    daily_totals[daily.date][key] = (
                        daily_tokens + source_tokens,
                        daily_cost + source.cost,
                    )

        return totals, dict(daily_totals)

    def _get_group_totals(
        self,
        group_members: dict[str, set[str]] | None,
        period_start: date | None,
        period_end: date | None,
    ) -> tuple[
        dict[str, tuple[int, float]],
        dict[date, dict[str, tuple[int, float]]],
    ]:
        totals: dict[str, tuple[int, float]] = dict.fromkeys(
            group_members or {},
            (0, 0.0),
        )
        daily_totals: dict[date, dict[str, tuple[int, float]]] = defaultdict(dict)

        for group_name, usernames in (group_members or {}).items():
            total_tokens = 0
            total_cost = 0.0
            for username in usernames:
                for payload in self._submission_store.get_user_payloads(username):
                    for daily in payload.contributions:
                        if period_start is not None and daily.date < period_start:
                            continue
                        if period_end is not None and daily.date > period_end:
                            continue
                        daily_tokens, daily_cost = daily_totals.setdefault(daily.date, {}).setdefault(
                            group_name,
                            (0, 0.0),
                        )
                        daily_totals[daily.date][group_name] = (
                            daily_tokens + daily.totals.tokens,
                            daily_cost + daily.totals.cost,
                        )
                        total_tokens += daily.totals.tokens
                        total_cost += daily.totals.cost
            totals[group_name] = (total_tokens, total_cost)

        return totals, dict(daily_totals)

    @staticmethod
    def _parse_period(period: str) -> tuple[date | None, date | None]:
        today = datetime.now(UTC).date()
        if period == "all":
            return None, None
        elif period == "month":
            return today - timedelta(days=29), today
        elif period in {"this_month", "this-month"}:
            return today.replace(day=1), today
        elif period == "last-month":
            period_end = today.replace(day=1) - timedelta(days=1)
            return period_end.replace(day=1), period_end
        elif period == "week":
            return today - timedelta(days=6), today
        else:
            return None, None
