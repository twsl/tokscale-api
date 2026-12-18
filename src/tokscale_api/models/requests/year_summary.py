from typing import Annotated, Any

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG
from tokscale_api.models.requests.date_range import DateRange


@dataclass(config=MODEL_CONFIG)
class YearSummary:
    year: str
    total_tokens: Annotated[int, Field(alias="totalTokens", json_schema_extra={"format": "int64"})]
    total_cost: Annotated[float, Field(alias="totalCost", json_schema_extra={"format": "double"})]
    range: DateRange
    cost_provenance: dict[str, Any] | None = Field(default=None, alias="costProvenance")
