from typing import Annotated, Any

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG


@dataclass(config=MODEL_CONFIG)
class DailyTotals:
    tokens: Annotated[int, Field(json_schema_extra={"format": "int64"})]
    cost: Annotated[float, Field(json_schema_extra={"format": "double"})]
    messages: int
    cost_is_complete: bool | None = Field(default=None, alias="costIsComplete")
    cost_provenance: dict[str, Any] | None = Field(default=None, alias="costProvenance")
