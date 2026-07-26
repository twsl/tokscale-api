from hashlib import sha256

from pydantic import TypeAdapter

from tokscale_api.core.database import SessionFactory, utc_now
from tokscale_api.models.db import SubmissionRow
from tokscale_api.models.exceptions import SubmissionValidationError
from tokscale_api.models.requests import SourceContribution, TokenBreakdown, TokenContributionData
from tokscale_api.models.responses import SubmitMetrics, SubmitResponse
from tokscale_api.models.user_identity import UserIdentity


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
