from typing import Annotated

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG


@dataclass(config=MODEL_CONFIG)
class SubmitMetrics:
    total_tokens: Annotated[int | None, Field(alias="totalTokens", json_schema_extra={"format": "int64"})] = None
    total_cost: Annotated[float | None, Field(alias="totalCost", json_schema_extra={"format": "double"})] = None
    active_days: Annotated[int | None, Field(alias="activeDays")] = None
    sources: list[str] | None = None
