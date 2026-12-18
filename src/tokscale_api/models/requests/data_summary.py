from typing import Annotated, Any

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG


@dataclass(config=MODEL_CONFIG)
class DataSummary:
    total_tokens: Annotated[int, Field(alias="totalTokens", json_schema_extra={"format": "int64"})]
    total_cost: Annotated[float, Field(alias="totalCost", json_schema_extra={"format": "double"})]
    total_days: Annotated[int, Field(alias="totalDays")]
    active_days: Annotated[int, Field(alias="activeDays")]
    average_per_day: Annotated[float, Field(alias="averagePerDay", json_schema_extra={"format": "double"})]
    max_cost_in_single_day: Annotated[float, Field(alias="maxCostInSingleDay", json_schema_extra={"format": "double"})]
    clients: list[str]
    models: list[str]
    cost_provenance: dict[str, Any] | None = Field(default=None, alias="costProvenance")
