from dataclasses import dataclass
from datetime import date, datetime, timedelta
from hashlib import sha256

from pydantic import TypeAdapter
from sqlalchemy import func, select

from tokscale_api.core.database import SessionFactory, utc_now
from tokscale_api.models.db import SubmissionRow
from tokscale_api.models.exceptions import SubmissionValidationError
from tokscale_api.models.requests import SourceContribution, TokenBreakdown, TokenContributionData
from tokscale_api.models.responses import SubmitMetrics, SubmitResponse
from tokscale_api.models.user_identity import UserIdentity


@dataclass(frozen=True)
class UserAggregate:
    username: str
    total_tokens: int
    total_cost: float
    submission_count: int
    first_submission_at: datetime | None
    last_submission_at: datetime | None


class SubmissionStore:
    def __init__(self, session_factory: SessionFactory | None = None) -> None:
        self._session_factory = session_factory
        self._payload_adapter = TypeAdapter(TokenContributionData)
        self._response_adapter = TypeAdapter(SubmitResponse)
        self._submissions: dict[str, SubmitResponse] = {}

    def get(self, submission_id: str) -> SubmitResponse | None:
        if self._session_factory is not None:
            with self._session_factory() as session:
                row = session.get(SubmissionRow, submission_id)
                if row is None:
                    return None
                return self._response_adapter.validate_json(row.response_json)
        return self._submissions.get(submission_id)

    def add(self, user: UserIdentity, payload: TokenContributionData, response: SubmitResponse) -> None:
        if response.submission_id is None:
            return
        if self._session_factory is not None:
            with self._session_factory() as session:
                session.merge(
                    SubmissionRow(
                        submission_id=response.submission_id,
                        username=user.username,
                        payload_json=self._payload_adapter.dump_json(payload, by_alias=True).decode(),
                        response_json=self._response_adapter.dump_json(response, by_alias=True).decode(),
                        total_tokens=payload.summary.total_tokens,
                        total_cost=payload.summary.total_cost,
                        created_at=utc_now(),
                    )
                )
                session.commit()
            return
        self._submissions[response.submission_id] = response

    def get_all_usernames(self) -> list[str]:
        if self._session_factory is not None:
            with self._session_factory() as session:
                stmt = select(SubmissionRow.username).distinct().order_by(SubmissionRow.username)
                result = session.execute(stmt)
                return [row[0] for row in result.fetchall()]
        return sorted({resp.username for resp in self._submissions.values() if resp.username})

    def get_user_submissions(self, username: str) -> list[SubmitResponse]:
        if self._session_factory is not None:
            with self._session_factory() as session:
                stmt = (
                    select(SubmissionRow)
                    .where(SubmissionRow.username == username)
                    .order_by(SubmissionRow.created_at.desc())
                )
                rows = session.execute(stmt).scalars().all()
                return [self._response_adapter.validate_json(row.response_json) for row in rows]
        return [resp for resp in self._submissions.values() if resp.username == username]

    def get_user_payloads(self, username: str) -> list[TokenContributionData]:
        if self._session_factory is not None:
            with self._session_factory() as session:
                stmt = (
                    select(SubmissionRow)
                    .where(SubmissionRow.username == username)
                    .order_by(SubmissionRow.created_at.desc())
                )
                rows = session.execute(stmt).scalars().all()
                return [self._payload_adapter.validate_json(row.payload_json) for row in rows]
        return []

    def get_all_payloads(self) -> list[TokenContributionData]:
        if self._session_factory is not None:
            with self._session_factory() as session:
                stmt = select(SubmissionRow).order_by(SubmissionRow.created_at.desc())
                rows = session.execute(stmt).scalars().all()
                return [self._payload_adapter.validate_json(row.payload_json) for row in rows]
        return []

    def delete_user_data(self, username: str) -> int:
        if self._session_factory is not None:
            with self._session_factory() as session:
                rows = session.query(SubmissionRow).filter(SubmissionRow.username == username).all()
                count = len(rows)
                for row in rows:
                    session.delete(row)
                session.commit()
                return count
        submission_ids = [
            submission_id for submission_id, response in self._submissions.items() if response.username == username
        ]
        for submission_id in submission_ids:
            del self._submissions[submission_id]
        return len(submission_ids)

    def get_leaderboard_data(
        self, period_start: date | None = None, period_end: date | None = None, sort_by: str = "tokens"
    ) -> list[UserAggregate]:
        if self._session_factory is not None:
            with self._session_factory() as session:
                if period_start is not None or period_end is not None:
                    rows = session.execute(select(SubmissionRow)).scalars().all()
                    aggregates: dict[str, UserAggregate] = {}
                    for row in rows:
                        payload = self._payload_adapter.validate_json(row.payload_json)
                        contributions = [
                            contribution
                            for contribution in payload.contributions
                            if (period_start is None or contribution.date >= period_start)
                            and (period_end is None or contribution.date <= period_end)
                        ]
                        if not contributions:
                            continue
                        total_tokens = sum(contribution.totals.tokens for contribution in contributions)
                        total_cost = sum(contribution.totals.cost for contribution in contributions)
                        current = aggregates.get(row.username)
                        if current is None:
                            aggregates[row.username] = UserAggregate(
                                username=row.username,
                                total_tokens=total_tokens,
                                total_cost=total_cost,
                                submission_count=1,
                                first_submission_at=row.created_at,
                                last_submission_at=row.created_at,
                            )
                        else:
                            aggregates[row.username] = UserAggregate(
                                username=row.username,
                                total_tokens=current.total_tokens + total_tokens,
                                total_cost=current.total_cost + total_cost,
                                submission_count=current.submission_count + 1,
                                first_submission_at=(
                                    row.created_at
                                    if current.first_submission_at is None
                                    else min(current.first_submission_at, row.created_at)
                                ),
                                last_submission_at=(
                                    row.created_at
                                    if current.last_submission_at is None
                                    else max(current.last_submission_at, row.created_at)
                                ),
                            )
                    return sorted(
                        aggregates.values(),
                        key=lambda aggregate: (
                            aggregate.total_cost if sort_by == "cost" else aggregate.total_tokens,
                            aggregate.username,
                        ),
                        reverse=True,
                    )
                stmt = select(
                    SubmissionRow.username,
                    func.sum(SubmissionRow.total_tokens).label("total_tokens"),
                    func.sum(SubmissionRow.total_cost).label("total_cost"),
                    func.count(SubmissionRow.submission_id).label("submission_count"),
                    func.min(SubmissionRow.created_at).label("first_submission_at"),
                    func.max(SubmissionRow.created_at).label("last_submission_at"),
                ).group_by(SubmissionRow.username)
                if period_start is not None:
                    stmt = stmt.where(SubmissionRow.created_at >= datetime.combine(period_start, datetime.min.time()))
                if period_end is not None:
                    stmt = stmt.where(SubmissionRow.created_at <= datetime.combine(period_end, datetime.max.time()))
                order_col = SubmissionRow.total_cost if sort_by == "cost" else SubmissionRow.total_tokens
                stmt = stmt.order_by(func.sum(order_col).desc())
                result = session.execute(stmt)
                return [
                    UserAggregate(
                        username=row.username,
                        total_tokens=row.total_tokens or 0,
                        total_cost=row.total_cost or 0.0,
                        submission_count=row.submission_count,
                        first_submission_at=row.first_submission_at,
                        last_submission_at=row.last_submission_at,
                    )
                    for row in result.fetchall()
                ]
        return []

    def get_user_aggregate(
        self, username: str, period_start: date | None = None, period_end: date | None = None
    ) -> UserAggregate | None:
        if self._session_factory is not None:
            with self._session_factory() as session:
                stmt = (
                    select(
                        SubmissionRow.username,
                        func.sum(SubmissionRow.total_tokens).label("total_tokens"),
                        func.sum(SubmissionRow.total_cost).label("total_cost"),
                        func.count(SubmissionRow.submission_id).label("submission_count"),
                        func.min(SubmissionRow.created_at).label("first_submission_at"),
                        func.max(SubmissionRow.created_at).label("last_submission_at"),
                    )
                    .where(SubmissionRow.username == username)
                    .group_by(SubmissionRow.username)
                )
                if period_start is not None:
                    stmt = stmt.where(SubmissionRow.created_at >= datetime.combine(period_start, datetime.min.time()))
                if period_end is not None:
                    stmt = stmt.where(SubmissionRow.created_at <= datetime.combine(period_end, datetime.max.time()))
                row = session.execute(stmt).fetchone()
                if row is None:
                    return None
                return UserAggregate(
                    username=row.username,
                    total_tokens=row.total_tokens or 0,
                    total_cost=row.total_cost or 0.0,
                    submission_count=row.submission_count,
                    first_submission_at=row.first_submission_at,
                    last_submission_at=row.last_submission_at,
                )
        return None


class SubmissionService:
    def __init__(self, store: SubmissionStore | None = None) -> None:
        self._store = store or SubmissionStore()
        self._payload_adapter = TypeAdapter(TokenContributionData)

    def submit(self, user: UserIdentity, payload: TokenContributionData) -> SubmitResponse:
        self._validate_date_ranges(payload)
        submission_id = self._submission_id(user, payload)
        existing = self._store.get(submission_id)
        if existing is not None:
            return existing

        response = SubmitResponse(
            submission_id=submission_id,
            username=user.username,
            metrics=SubmitMetrics(
                total_tokens=payload.summary.total_tokens,
                total_cost=payload.summary.total_cost,
                active_days=sum(contribution.totals.messages > 0 for contribution in payload.contributions),
                sources=sorted(
                    {source.client for contribution in payload.contributions for source in contribution.clients}
                ),
            ),
            warnings=self._warnings(payload),
        )
        self._store.add(user, payload, response)
        return response

    @staticmethod
    def _validate_date_ranges(payload: TokenContributionData) -> None:
        details: list[str] = []
        if payload.meta.date_range.end < payload.meta.date_range.start:
            details.append("Date range is invalid: end date is before start date")
        for year in payload.years:
            if year.range.end < year.range.start:
                details.append(f"Year {year.year}: end date is before start date")
        if details:
            raise SubmissionValidationError(details)

    def _submission_id(self, user: UserIdentity, payload: TokenContributionData) -> str:
        encoded = self._payload_adapter.dump_json(payload, by_alias=True)
        digest = sha256(user.username.encode() + b":" + encoded).hexdigest()[:16]
        return f"sub_{digest}"

    @staticmethod
    def _warnings(payload: TokenContributionData) -> list[str]:
        warnings: list[str] = []
        for contribution in payload.contributions:
            if not payload.meta.date_range.start <= contribution.date <= payload.meta.date_range.end:
                warnings.append(f"Contribution date {contribution.date.isoformat()} is outside the declared date range")
            for source in contribution.clients:
                if (
                    source.cost > 0
                    and SubmissionService._token_total(source.tokens) == 0
                    and not SubmissionService._is_legacy_cursor(source)
                ):
                    warnings.append(
                        f"Cost submitted without tokens for client '{source.client}' and model '{source.model_id}'"
                    )
        return warnings

    @staticmethod
    def _is_legacy_cursor(source: SourceContribution) -> bool:
        return source.client == "cursor" and source.model_id == "premium-tool-call"

    @staticmethod
    def _token_total(tokens: TokenBreakdown) -> int:
        return tokens.input + tokens.output + tokens.cache_read + tokens.cache_write + tokens.reasoning
