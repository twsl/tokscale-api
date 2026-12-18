from copy import deepcopy
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

from pydantic import TypeAdapter
from sqlalchemy import func, select

from tokscale_api.core.database import SessionFactory, utc_now
from tokscale_api.models.db import SubmissionReceiptRow, SubmissionRow
from tokscale_api.models.exceptions import SubmissionValidationError
from tokscale_api.models.requests import (
    DailyContribution,
    DateRange,
    SourceContribution,
    TokenBreakdown,
    TokenContributionData,
    YearSummary,
)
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
        self._payloads: dict[str, TokenContributionData] = {}
        self._receipts: dict[str, SubmissionReceiptRow] = {}

    def get(self, submission_id: str) -> SubmitResponse | None:
        if self._session_factory is not None:
            with self._session_factory() as session:
                row = session.get(SubmissionRow, submission_id)
                if row is None:
                    return None
                return self._response_adapter.validate_json(row.response_json)
        return self._submissions.get(submission_id)

    def get_payload(self, submission_id: str) -> TokenContributionData | None:
        if self._session_factory is not None:
            with self._session_factory() as session:
                row = session.get(SubmissionRow, submission_id)
                if row is None:
                    return None
                return self._payload_adapter.validate_json(row.payload_json)
        return self._payloads.get(submission_id)

    def record_receipt(
        self,
        user: UserIdentity,
        submission_id: str,
        raw_payload_json: str,
        payload: TokenContributionData,
    ) -> None:
        receipt_id = f"rcpt_{uuid4().hex}"
        raw_payload = raw_payload_json.encode("utf-8")
        receipt = SubmissionReceiptRow(
            receipt_id=receipt_id,
            submission_id=submission_id,
            username=user.username,
            payload_sha256=sha256(raw_payload).hexdigest(),
            raw_payload_json=raw_payload_json,
            device_id=payload.device.id if payload.device else None,
            device_name=payload.device.name if payload.device else None,
            schema_version=2
            if payload.device
            else (1 if any(c.timestamp_ms is not None for c in payload.contributions) else 0),
            backfill_origin=(payload.provenance or {}).get("origin") if isinstance(payload.provenance, dict) else None,
            received_at=utc_now(),
        )
        if self._session_factory is not None:
            with self._session_factory() as session:
                session.add(receipt)
                session.commit()
            return
        self._receipts[receipt_id] = receipt

    def get_receipts(self, username: str) -> list[SubmissionReceiptRow]:
        if self._session_factory is not None:
            with self._session_factory() as session:
                rows = (
                    session.execute(
                        select(SubmissionReceiptRow)
                        .where(SubmissionReceiptRow.username == username)
                        .order_by(SubmissionReceiptRow.received_at.desc())
                    )
                    .scalars()
                    .all()
                )
                return list(rows)
        return [receipt for receipt in self._receipts.values() if receipt.username == username]

    def add(self, user: UserIdentity, payload: TokenContributionData, response: SubmitResponse) -> None:
        if response.submission_id is None:
            return
        if self._session_factory is not None:
            with self._session_factory() as session:
                existing = session.get(SubmissionRow, response.submission_id)
                session.merge(
                    SubmissionRow(
                        submission_id=response.submission_id,
                        username=user.username,
                        payload_json=self._payload_adapter.dump_json(payload, by_alias=True).decode(),
                        response_json=self._response_adapter.dump_json(response, by_alias=True).decode(),
                        total_tokens=payload.summary.total_tokens,
                        total_cost=payload.summary.total_cost,
                        created_at=existing.created_at if existing is not None else utc_now(),
                    )
                )
                session.commit()
            return
        self._submissions[response.submission_id] = response
        self._payloads[response.submission_id] = payload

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
        return [
            payload
            for submission_id, payload in self._payloads.items()
            if self._submissions[submission_id].username == username
        ]

    def get_all_payloads(self) -> list[TokenContributionData]:
        if self._session_factory is not None:
            with self._session_factory() as session:
                stmt = select(SubmissionRow).order_by(SubmissionRow.created_at.desc())
                rows = session.execute(stmt).scalars().all()
                return [self._payload_adapter.validate_json(row.payload_json) for row in rows]
        return list(self._payloads.values())

    def rename_device(self, username: str, device_id: str, name: str | None) -> bool:
        if self._session_factory is not None:
            with self._session_factory() as session:
                rows = session.execute(select(SubmissionRow).where(SubmissionRow.username == username)).scalars()
                updated = False
                for row in rows:
                    payload = self._payload_adapter.validate_json(row.payload_json)
                    if payload.device is None or payload.device.id != device_id:
                        continue
                    payload.device.name = name
                    row.payload_json = self._payload_adapter.dump_json(payload, by_alias=True).decode()
                    updated = True
                if updated:
                    session.commit()
                return updated
        updated = False
        for submission_id, payload in self._payloads.items():
            if self._submissions[submission_id].username != username:
                continue
            if payload.device is None or payload.device.id != device_id:
                continue
            payload.device.name = name
            updated = True
        return updated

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
            del self._payloads[submission_id]
        return len(submission_ids)

    def get_device_payloads(self, username: str, device_id: str) -> list[TokenContributionData]:
        return [
            payload
            for payload in self.get_user_payloads(username)
            if payload.device is not None and payload.device.id == device_id
        ]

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
        matching_payloads: list[tuple[TokenContributionData, datetime]] = []
        if self._session_factory is not None:
            with self._session_factory() as session:
                rows = session.execute(select(SubmissionRow).where(SubmissionRow.username == username)).scalars().all()
                for row in rows:
                    payload = self._payload_adapter.validate_json(row.payload_json)
                    matching_payloads.append((payload, row.created_at))
        else:
            for submission_id, payload in self._payloads.items():
                response = self._submissions[submission_id]
                if response.username == username:
                    matching_payloads.append((payload, utc_now()))

        total_tokens = 0
        total_cost = 0.0
        submission_count = 0
        first_submission_at: datetime | None = None
        last_submission_at: datetime | None = None
        for payload, created_at in matching_payloads:
            contributions = [
                contribution
                for contribution in payload.contributions
                if (period_start is None or contribution.date >= period_start)
                and (period_end is None or contribution.date <= period_end)
            ]
            if not contributions:
                continue
            submission_count += 1
            total_tokens += sum(contribution.totals.tokens for contribution in contributions)
            total_cost += sum(contribution.totals.cost for contribution in contributions)
            first_submission_at = created_at if first_submission_at is None else min(first_submission_at, created_at)
            last_submission_at = created_at if last_submission_at is None else max(last_submission_at, created_at)

        if submission_count == 0:
            return None
        return UserAggregate(
            username=username,
            total_tokens=total_tokens,
            total_cost=total_cost,
            submission_count=submission_count,
            first_submission_at=first_submission_at,
            last_submission_at=last_submission_at,
        )


class SubmissionService:
    def __init__(self, store: SubmissionStore | None = None) -> None:
        self._store = store or SubmissionStore()
        self._payload_adapter = TypeAdapter(TokenContributionData)

    def submit(
        self,
        user: UserIdentity,
        payload: TokenContributionData,
        raw_payload: str | None = None,
    ) -> SubmitResponse:
        self._validate_date_ranges(payload)
        submission_id = self._submission_id(user, payload)
        if raw_payload is not None:
            self._store.record_receipt(user, submission_id, raw_payload, payload)
        existing = self._store.get(submission_id)
        existing_payload = self._store.get_payload(submission_id) if existing is not None else None
        mode = "create"
        if existing is not None and existing_payload is not None:
            if self._payload_adapter.dump_json(existing_payload, by_alias=True) == self._payload_adapter.dump_json(
                payload, by_alias=True
            ):
                existing.metrics = self._user_metrics(user.username, existing_payload)
                self._store.add(user, existing_payload, existing)
                return existing
            merged_payload = self._merge_payload(existing_payload, payload)
            if self._payload_adapter.dump_json(merged_payload, by_alias=True) == self._payload_adapter.dump_json(
                existing_payload, by_alias=True
            ):
                existing.metrics = self._user_metrics(user.username, existing_payload)
                self._store.add(user, existing_payload, existing)
                return existing
            payload = merged_payload
            mode = "merge"

        response = SubmitResponse(
            submission_id=submission_id,
            username=user.username,
            mode=mode,
            warnings=self._warnings(payload),
        )
        response.metrics = self._user_metrics(user.username, payload)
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
        device_id = payload.device.id if payload.device is not None else "legacy"
        encoded = f"{user.username}:{device_id}".encode()
        digest = sha256(encoded).hexdigest()[:16]
        return f"sub_{digest}"

    def _merge_payload(self, existing: TokenContributionData, incoming: TokenContributionData) -> TokenContributionData:
        merged = deepcopy(existing)
        scan_scope = incoming.scan_scope or {}
        previous_scope = merged.scan_scope or {}
        full_history_clients = set(scan_scope.get("fullHistoryClients", []))
        if scan_scope.get("fullHistory") and not full_history_clients:
            full_history_clients = set((scan_scope.get("parserVersions") or {}).keys())
        complete_day_clients = set(scan_scope.get("completeDayClients", []))
        previous_versions = previous_scope.get("parserVersions", {})
        incoming_versions = scan_scope.get("parserVersions", {})
        if not isinstance(previous_versions, dict):
            previous_versions = {}
        if not isinstance(incoming_versions, dict):
            incoming_versions = {}
        changed_versions = {
            client
            for client, version in incoming_versions.items()
            if client in previous_versions and previous_versions[client] != version
        }
        frozen_clients = changed_versions - full_history_clients - complete_day_clients
        recount_proofs = scan_scope.get("recountProofs", {})
        if not isinstance(recount_proofs, dict):
            recount_proofs = {}

        days = {contribution.date: contribution for contribution in merged.contributions}
        incoming_dates = {contribution.date for contribution in incoming.contributions}
        for existing_day in merged.contributions:
            if existing_day.date in incoming_dates or not any(
                source.client in full_history_clients for source in existing_day.clients
            ):
                continue
            empty_day = deepcopy(existing_day)
            empty_day.clients = []
            empty_day.totals.tokens = 0
            empty_day.totals.cost = 0
            empty_day.totals.messages = 0
            empty_day.token_breakdown = TokenBreakdown(
                input=0,
                output=0,
                cache_read=0,
                cache_write=0,
                reasoning=0,
            )
            replaced_day = self._merge_day(existing_day, empty_day, full_history_clients, set(), {})
            if replaced_day.clients:
                days[existing_day.date] = replaced_day
            else:
                days.pop(existing_day.date, None)

        for incoming_day in incoming.contributions:
            existing_day = days.get(incoming_day.date)
            day_to_merge = incoming_day
            if frozen_clients:
                day_to_merge = deepcopy(incoming_day)
                day_to_merge.clients = [
                    source for source in incoming_day.clients if source.client not in frozen_clients
                ]
            if existing_day is None:
                if incoming_day.clients and not day_to_merge.clients:
                    continue
                days[incoming_day.date] = deepcopy(day_to_merge)
                continue
            days[incoming_day.date] = self._merge_day(
                existing_day,
                day_to_merge,
                full_history_clients,
                complete_day_clients,
                recount_proofs,
            )

        merged.contributions = [days[day] for day in sorted(days)]
        merged.meta.generated_at = incoming.meta.generated_at
        merged.meta.date_range = DateRange(
            start=min(merged.meta.date_range.start, incoming.meta.date_range.start),
            end=max(merged.meta.date_range.end, incoming.meta.date_range.end),
        )
        if incoming.device is not None:
            merged.device = deepcopy(incoming.device)
        if incoming.time_metrics is not None:
            if merged.time_metrics is None:
                merged.time_metrics = deepcopy(incoming.time_metrics)
            else:
                for field in (
                    "total_active_time_ms",
                    "longest_continuous_ms",
                    "max_concurrent_sessions",
                    "session_count",
                ):
                    setattr(
                        merged.time_metrics,
                        field,
                        max(getattr(merged.time_metrics, field), getattr(incoming.time_metrics, field)),
                    )
        merged.mcp_servers = sorted(set(merged.mcp_servers or []) | set(incoming.mcp_servers or [])) or None
        merged.scan_scope = deepcopy(incoming.scan_scope)
        if frozen_clients and isinstance(merged.scan_scope, dict):
            preserved_scope = merged.scan_scope
            preserved_versions = preserved_scope.get("parserVersions", {})
            preserved_versions = dict(preserved_versions) if isinstance(preserved_versions, dict) else {}
            for client in frozen_clients:
                if client in previous_versions:
                    preserved_versions[client] = previous_versions[client]
            preserved_scope["parserVersions"] = preserved_versions
        merged.provenance = deepcopy(incoming.provenance or merged.provenance)
        self._refresh_summary(merged)
        return merged

    def _merge_day(
        self,
        existing: DailyContribution,
        incoming: DailyContribution,
        full_history_clients: set[str],
        complete_day_clients: set[str],
        recount_proofs: dict[str, object],
    ) -> DailyContribution:
        merged = deepcopy(existing)
        replaced_clients = full_history_clients | complete_day_clients
        source_map = {
            (source.client, source.model_id): source
            for source in merged.clients
            if source.client not in replaced_clients
        }
        recount_applied = False
        for client, raw_date_proofs in recount_proofs.items():
            if not isinstance(raw_date_proofs, dict):
                continue
            client_date_proofs = raw_date_proofs.get(incoming.date.isoformat())
            if not isinstance(client_date_proofs, dict):
                continue
            for model_id, raw_proof in client_date_proofs.items():
                if not isinstance(raw_proof, dict):
                    continue
                previous_sources = [
                    source for source in existing.clients if source.client == client and source.model_id == model_id
                ]
                corrected_sources = [
                    source for source in incoming.clients if source.client == client and source.model_id == model_id
                ]
                if not self._recount_cell_matches(
                    previous_sources, raw_proof.get("previous")
                ) or not self._recount_cell_matches(corrected_sources, raw_proof.get("corrected")):
                    continue
                for key in list(source_map):
                    if key[0] == client and key[1] == model_id:
                        del source_map[key]
                recount_applied = True

        for source in incoming.clients:
            key = (source.client, source.model_id)
            old_source = source_map.get(key)
            if old_source is None:
                source_map[key] = deepcopy(source)
                continue
            for field in ("input", "output", "cache_read", "cache_write", "reasoning"):
                setattr(old_source.tokens, field, max(getattr(old_source.tokens, field), getattr(source.tokens, field)))
            old_source.cost = max(old_source.cost, source.cost)
            old_source.messages = max(old_source.messages, source.messages)
            providers = {
                provider.strip()
                for provider in ((old_source.provider_id or "").split(", ") + (source.provider_id or "").split(", "))
                if provider.strip()
            }
            old_source.provider_id = ", ".join(sorted(providers)) if providers else None
            old_source.provenance = deepcopy(source.provenance or old_source.provenance)

        merged.clients = list(source_map.values())
        merged.timestamp_ms = (
            min(value for value in (merged.timestamp_ms, incoming.timestamp_ms) if value is not None)
            if merged.timestamp_ms is not None or incoming.timestamp_ms is not None
            else None
        )
        merged.active_time_ms = (
            max(value for value in (merged.active_time_ms, incoming.active_time_ms) if value is not None)
            if merged.active_time_ms is not None or incoming.active_time_ms is not None
            else None
        )
        if incoming.totals.cost_is_complete is False or merged.totals.cost_is_complete is False:
            merged.totals.cost_is_complete = False
        elif incoming.totals.cost_is_complete is not None:
            merged.totals.cost_is_complete = incoming.totals.cost_is_complete

        replaced_existing_client = any(source.client in replaced_clients for source in existing.clients)
        if merged.clients or replaced_existing_client or recount_applied:
            totals = dict.fromkeys(("input", "output", "cache_read", "cache_write", "reasoning"), 0)
            for source in merged.clients:
                for field in totals:
                    totals[field] += getattr(source.tokens, field)
            merged.token_breakdown = TokenBreakdown(**totals)
            merged.totals.tokens = sum(totals.values())
            merged.totals.cost = sum(source.cost for source in merged.clients)
            merged.totals.messages = sum(source.messages for source in merged.clients)
        return merged

    @staticmethod
    def _recount_cell_matches(sources: list[SourceContribution], value: object) -> bool:
        if not isinstance(value, dict):
            return False
        raw_tokens = value.get("tokens")
        if not isinstance(raw_tokens, dict):
            return False
        token_fields = {
            "input": "input",
            "output": "output",
            "cache_read": "cacheRead",
            "cache_write": "cacheWrite",
            "reasoning": "reasoning",
        }
        for field, alias in token_fields.items():
            expected = raw_tokens.get(alias)
            if isinstance(expected, bool) or not isinstance(expected, int):
                return False
            if sum(getattr(source.tokens, field) for source in sources) != expected:
                return False
        expected_cost = value.get("cost")
        if isinstance(expected_cost, bool) or not isinstance(expected_cost, (int, float)):
            return False
        actual_cost = sum(source.cost for source in sources)
        if abs(actual_cost - expected_cost) > 0.0001:
            return False
        expected_messages = value.get("messages")
        if isinstance(expected_messages, bool) or not isinstance(expected_messages, int):
            return False
        return sum(source.messages for source in sources) == expected_messages

    @staticmethod
    def _refresh_summary(payload: TokenContributionData) -> None:
        summary = payload.summary
        contributions = payload.contributions
        summary.total_tokens = sum(day.totals.tokens for day in contributions)
        summary.total_cost = sum(day.totals.cost for day in contributions)
        summary.total_days = len(contributions)
        summary.active_days = sum(day.totals.tokens > 0 or day.totals.cost > 0 for day in contributions)
        summary.average_per_day = summary.total_tokens / summary.total_days if summary.total_days else 0
        summary.max_cost_in_single_day = max((day.totals.cost for day in contributions), default=0)
        summary.clients = sorted({source.client for day in contributions for source in day.clients})
        summary.models = sorted({source.model_id for day in contributions for source in day.clients})
        years: dict[int, list[DailyContribution]] = {}
        for contribution in contributions:
            years.setdefault(contribution.date.year, []).append(contribution)
        payload.years = [
            YearSummary(
                year=str(year),
                total_tokens=sum(day.totals.tokens for day in year_days),
                total_cost=sum(day.totals.cost for day in year_days),
                range=DateRange(start=min(day.date for day in year_days), end=max(day.date for day in year_days)),
            )
            for year, year_days in sorted(years.items())
        ]

    def _user_metrics(self, username: str, current: TokenContributionData) -> SubmitMetrics:
        user = UserIdentity(username=username)
        current_id = self._submission_id(user, current)
        payloads = [
            payload
            for payload in self._store.get_user_payloads(username)
            if self._submission_id(user, payload) != current_id
        ]
        payloads.append(current)
        days = [day for payload in payloads for day in payload.contributions]
        dates = [day.date for day in days]
        return SubmitMetrics(
            total_tokens=sum(payload.summary.total_tokens for payload in payloads),
            total_cost=sum(payload.summary.total_cost for payload in payloads),
            active_days=len({day.date for day in days if day.totals.tokens > 0 or day.totals.cost > 0}),
            clients=sorted({source.client for day in days for source in day.clients}),
            sources=sorted({source.client for day in days for source in day.clients}),
            date_range=DateRange(start=min(dates), end=max(dates)) if dates else None,
        )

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
