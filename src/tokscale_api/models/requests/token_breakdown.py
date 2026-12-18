from typing import Annotated

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG


@dataclass(config=MODEL_CONFIG)
class TokenBreakdown:
    input: Annotated[int, Field(json_schema_extra={"format": "int64"})]
    output: Annotated[int, Field(json_schema_extra={"format": "int64"})]
    cache_read: Annotated[int, Field(alias="cacheRead", json_schema_extra={"format": "int64"})]
    cache_write: Annotated[int, Field(alias="cacheWrite", json_schema_extra={"format": "int64"})]
    reasoning: Annotated[int, Field(json_schema_extra={"format": "int64"})]
    cache_write_1h: Annotated[int, Field(alias="cacheWrite1h", json_schema_extra={"format": "int64"})] = 0
