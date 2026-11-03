from datetime import date
from typing import Annotated

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG
from tokscale_api.models.requests.daily_totals import DailyTotals
from tokscale_api.models.requests.source_contribution import SourceContribution
from tokscale_api.models.requests.token_breakdown import TokenBreakdown


@dataclass(config=MODEL_CONFIG)
class DailyContribution:
    date: date
    totals: DailyTotals
    intensity: Annotated[int, Field(ge=0, le=255)]
    token_breakdown: Annotated[TokenBreakdown, Field(alias="tokenBreakdown")]
    clients: list[SourceContribution]
    timestamp_ms: int | None = Field(default=None, alias="timestampMs")
    active_time_ms: int | None = Field(default=None, alias="activeTimeMs", json_schema_extra={"format": "int64"})
