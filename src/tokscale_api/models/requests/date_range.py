from datetime import date
from typing import Annotated

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG


@dataclass(config=MODEL_CONFIG)
class DateRange:
    start: Annotated[date, Field(description="Start date of the data range (ISO 8601 date)")]
    end: Annotated[date, Field(description="End date of the data range (ISO 8601 date)")]
