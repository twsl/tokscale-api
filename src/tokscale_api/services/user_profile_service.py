from collections import defaultdict
from datetime import date, timedelta

from tokscale_api.core.submission_service import SubmissionStore
from tokscale_api.core.token_store import TokenStore
from tokscale_api.models.requests import TokenContributionData
from tokscale_api.models.responses import DeviceStats, TokenMix, UsageOverTime, UserProfile


class UserProfileService:
    def __init__(self, submission_store: SubmissionStore, token_store: TokenStore) -> None:
        self._submission_store = submission_store
        self._token_store = token_store

    def get_user_profile(self, username: str, period: str = "all") -> UserProfile | None:
        period_start, period_end = self._parse_period(period)
        aggregate = self._submission_store.get_user_aggregate(username, period_start, period_end)
        if aggregate is None:
            return None
        user = self._token_store.get_by_username(username)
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
        return [
            DeviceStats(
                device_id=device_id,
                device_name=str(stats["name"]),
                total_tokens=int(stats["tokens"]),
                total_cost=float(stats["cost"]),
                submission_count=int(stats["count"]),
                last_submitted_at=None,
            )
            for device_id, stats in devices.items()
        ]

    def get_user_usage_over_time(self, username: str, period: str = "all") -> list[UsageOverTime]:
        period_start, period_end = self._parse_period(period)
        payloads = self._submission_store.get_user_payloads(username)
        daily_data: dict[date, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for payload in payloads:
            for daily in payload.contributions:
                if period_start and daily.date < period_start:
                    continue
                if period_end and daily.date > period_end:
                    continue
                for source in daily.clients:
                    daily_data[daily.date][source.model_id] += (
                        source.tokens.input
                        + source.tokens.output
                        + source.tokens.cache_read
                        + source.tokens.cache_write
                        + source.tokens.reasoning
                    )
        result = []
        for d, by_model in sorted(daily_data.items()):
            total = sum(by_model.values())
            result.append(
                UsageOverTime(
                    date=d,
                    total_tokens=total,
                    total_cost=0.0,
                    by_model=dict(by_model),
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
        today = date.today()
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
