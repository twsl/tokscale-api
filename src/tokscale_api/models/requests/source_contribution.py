from typing import Annotated, Any

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG
from tokscale_api.models.requests.token_breakdown import TokenBreakdown


@dataclass(config=MODEL_CONFIG)
class SourceContribution:
    client: str
    model_id: Annotated[str, Field(alias="modelId")]
    tokens: TokenBreakdown
    cost: Annotated[float, Field(json_schema_extra={"format": "double"})]
    messages: int
    provider_id: str | None = Field(default=None, alias="providerId")
    provenance: dict[str, Any] | None = None
    cost_provenance: dict[str, Any] | None = Field(default=None, alias="costProvenance")
