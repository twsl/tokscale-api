from typing import Annotated

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG


@dataclass(config=MODEL_CONFIG)
class TimeMetrics:
    total_active_time_ms: Annotated[int, Field(alias="totalActiveTimeMs", json_schema_extra={"format": "int64"})]
    longest_continuous_ms: Annotated[int, Field(alias="longestContinuousMs", json_schema_extra={"format": "int64"})]
    max_concurrent_sessions: Annotated[int, Field(alias="maxConcurrentSessions")]
    session_count: Annotated[int, Field(alias="sessionCount")]
