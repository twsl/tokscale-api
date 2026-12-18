from collections import defaultdict
from datetime import UTC, date, datetime, timedelta

from tokscale_api.core.submission_service import SubmissionStore
from tokscale_api.core.token_store import TokenStore
from tokscale_api.models.requests import DailyContribution, TokenContributionData
from tokscale_api.models.responses import DeviceStats, TokenMix, UsageOverTime, UserProfile
from tokscale_api.models.responses.user_profile import ProfileUsageDetails


class UserProfileService:
    def __init__(self, submission_store: SubmissionStore, token_store: TokenStore) -> None:
        self._submission_store = submission_store
        self._token_store = token_store

    def get_user_profile(self, username: str, period: str = "all") -> UserProfile | None:
        period_start, period_end = self._parse_period(period)
        aggregate = self._submission_store.get_user_aggregate(username, period_start, period_end)
        user = self._token_store.get_by_username(username)
        if aggregate is None:
            if user is None:
                return None
            return UserProfile(username=username, avatar_url=user.avatar_url)
        payloads = self._submission_store.get_user_payloads(username)
        active_days = self._count_active_days(payloads, period_start, period_end)
        return UserProfile(
            username=username,
            avatar_url=user.avatar_url if user else None,
            total_tokens=aggregate.total_tokens,
            total_cost=aggregate.total_cost,
            active_days=active_days,
            submission_count=aggregate.submission_count,
            first_submission_at=aggregate.first_submission_at,
            last_submission_at=aggregate.last_submission_at,
        )

    def get_user_contributions(self, username: str, period: str = "all") -> list[tuple[date, int, float, int]]:
        period_start, period_end = self._parse_period(period)
        payloads = self._submission_store.get_user_payloads(username)
        contributions: dict[date, tuple[int, float, int]] = {}
        for payload in payloads:
            for daily in payload.contributions:
                if period_start and daily.date < period_start:
                    continue
                if period_end and daily.date > period_end:
                    continue
                if daily.date not in contributions:
                    contributions[daily.date] = (0, 0.0, 0)
                tokens, cost, messages = contributions[daily.date]
                contributions[daily.date] = (
                    tokens + daily.totals.tokens,
                    cost + daily.totals.cost,
                    messages + daily.totals.messages,
                )
        return [(d, t, c, m) for d, (t, c, m) in sorted(contributions.items())]

    def get_user_daily_details(self, username: str, day: date) -> list[DailyContribution]:
        payloads = self._submission_store.get_user_payloads(username)
        return [daily for payload in payloads for daily in payload.contributions if daily.date == day]

    def get_user_token_mix(self, username: str, period: str = "all") -> TokenMix:
        period_start, period_end = self._parse_period(period)
        payloads = self._submission_store.get_user_payloads(username)
        input_tokens = 0
        output_tokens = 0
        cache_read_tokens = 0
        cache_write_tokens = 0
        reasoning_tokens = 0
        for payload in payloads:
            for daily in payload.contributions:
                if period_start and daily.date < period_start:
                    continue
                if period_end and daily.date > period_end:
                    continue
                input_tokens += daily.token_breakdown.input
                output_tokens += daily.token_breakdown.output
                cache_read_tokens += daily.token_breakdown.cache_read
                cache_write_tokens += daily.token_breakdown.cache_write
                reasoning_tokens += daily.token_breakdown.reasoning
        return TokenMix(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_read_tokens=cache_read_tokens,
            cache_write_tokens=cache_write_tokens,
            reasoning_tokens=reasoning_tokens,
        )

    def get_user_devices(self, username: str, period: str = "all") -> list[DeviceStats]:
        period_start, period_end = self._parse_period(period)
        payloads = self._submission_store.get_user_payloads(username)
        devices: dict[str | None, dict[str, int | float | str]] = defaultdict(
            lambda: {"tokens": 0, "cost": 0.0, "count": 0, "name": "Unnamed device"}
        )
        active_dates: dict[str | None, set[date]] = defaultdict(set)
        for payload in payloads:
            daily_contributions = [
                daily
                for daily in payload.contributions
                if (period_start is None or daily.date >= period_start)
                and (period_end is None or daily.date <= period_end)
            ]
            if not daily_contributions:
                continue
            device_id = payload.device.id if payload.device else None
            device_name = payload.device.name if payload.device else None
            key = device_id or device_name or "unknown"
            devices[key]["tokens"] = int(devices[key]["tokens"]) + sum(
                daily.totals.tokens for daily in daily_contributions
            )
            devices[key]["cost"] = float(devices[key]["cost"]) + sum(daily.totals.cost for daily in daily_contributions)
            devices[key]["count"] = int(devices[key]["count"]) + 1
            devices[key]["name"] = device_name or "Unnamed device"
            active_dates[key].update(daily.date for daily in daily_contributions if daily.totals.messages > 0)
        return [
            DeviceStats(
                device_id=device_id,
                device_name=str(stats["name"]),
                total_tokens=int(stats["tokens"]),
                total_cost=float(stats["cost"]),
                submission_count=int(stats["count"]),
                last_submitted_at=None,
                active_days=len(active_dates[device_id]),
            )
            for device_id, stats in devices.items()
        ]

    def get_user_usage_details(self, username: str) -> ProfileUsageDetails:
        payloads = self._submission_store.get_user_payloads(username)
        models: set[str] = set()
        providers: set[str] = set()
        mcp_servers: set[str] = set()
        session_count = 0
        for payload in payloads:
            if payload.time_metrics:
                session_count += payload.time_metrics.session_count
            mcp_servers.update(payload.mcp_servers or [])
            for daily in payload.contributions:
                for source in daily.clients:
                    models.add(source.model_id)
                    providers.add(source.client)
        return ProfileUsageDetails(
            session_count=session_count,
            models=sorted(models),
            providers=sorted(providers),
            mcp_servers=sorted(mcp_servers),
        )

    def get_user_usage_over_time(self, username: str, period: str = "all") -> list[UsageOverTime]:
        period_start, period_end = self._parse_period(period)
        payloads = self._submission_store.get_user_payloads(username)
        daily_data: dict[date, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        daily_costs: dict[date, float] = defaultdict(float)
        daily_model_costs: dict[date, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        daily_provider_models: dict[date, dict[str, dict[str, int]]] = defaultdict(
            lambda: defaultdict(lambda: defaultdict(int))
        )
        daily_provider_model_costs: dict[date, dict[str, dict[str, float]]] = defaultdict(
            lambda: defaultdict(lambda: defaultdict(float))
        )
        for payload in payloads:
            for daily in payload.contributions:
                if period_start and daily.date < period_start:
                    continue
                if period_end and daily.date > period_end:
                    continue
                daily_costs[daily.date] += daily.totals.cost
                if not daily.clients and daily.totals.tokens > 0:
                    daily_data[daily.date]["Other"] += daily.totals.tokens
                    daily_model_costs[daily.date]["Other"] += daily.totals.cost
                    daily_provider_models[daily.date]["Other"]["Other"] += daily.totals.tokens
                    daily_provider_model_costs[daily.date]["Other"]["Other"] += daily.totals.cost
                for source in daily.clients:
                    source_tokens = (
                        source.tokens.input
                        + source.tokens.output
                        + source.tokens.cache_read
                        + source.tokens.cache_write
                        + source.tokens.reasoning
                    )
                    provider = source.client or "Other"
                    daily_data[daily.date][source.model_id] += source_tokens
                    daily_model_costs[daily.date][source.model_id] += source.cost
                    daily_provider_models[daily.date][provider][source.model_id] += source_tokens
                    daily_provider_model_costs[daily.date][provider][source.model_id] += source.cost
        result = []
        for d in sorted(daily_costs.keys() | daily_data.keys()):
            by_model = dict(daily_data[d])
            result.append(
                UsageOverTime(
                    date=d,
                    total_tokens=sum(by_model.values()),
                    total_cost=daily_costs[d],
                    by_model=by_model,
                    by_model_cost=dict(daily_model_costs[d]),
                    by_provider_model={provider: dict(models) for provider, models in daily_provider_models[d].items()},
                    by_provider_model_cost={
                        provider: dict(models) for provider, models in daily_provider_model_costs[d].items()
                    },
                )
            )
        return result

    def _count_active_days(
        self, payloads: list[TokenContributionData], period_start: date | None, period_end: date | None
    ) -> int:
        active_days: set[date] = set()
        for payload in payloads:
            for daily in payload.contributions:
                if period_start and daily.date < period_start:
                    continue
                if period_end and daily.date > period_end:
                    continue
                if daily.totals.messages > 0:
                    active_days.add(daily.date)
        return len(active_days)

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
        elif period.startswith("custom:"):
            parts = period.split(":", 2)
            if len(parts) == 3:
                try:
                    custom_start = date.fromisoformat(parts[1])
                    custom_end = date.fromisoformat(parts[2])
                    if custom_start <= custom_end:
                        return custom_start, custom_end
                except ValueError:
                    pass
            return None, None
        elif period == "week":
            return today - timedelta(days=6), today
        else:
            return None, None
