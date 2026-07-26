from datetime import datetime
from typing import Annotated

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG
from tokscale_api.models.requests.date_range import DateRange


@dataclass(config=MODEL_CONFIG)
class ExportMeta:
    generated_at: Annotated[datetime, Field(alias="generatedAt")]
    version: str
    date_range: Annotated[DateRange, Field(alias="dateRange")]
