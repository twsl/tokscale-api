from typing import Annotated, Any

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG
from tokscale_api.models.requests.daily_contribution import DailyContribution
from tokscale_api.models.requests.data_summary import DataSummary
from tokscale_api.models.requests.export_meta import ExportMeta
from tokscale_api.models.requests.submit_device import SubmitDevice
from tokscale_api.models.requests.time_metrics import TimeMetrics
from tokscale_api.models.requests.year_summary import YearSummary


@dataclass(config=MODEL_CONFIG)
class TokenContributionData:
    meta: ExportMeta
    summary: DataSummary
    years: list[YearSummary]
    contributions: list[DailyContribution]
    device: SubmitDevice | None = None
    time_metrics: TimeMetrics | None = Field(default=None, alias="timeMetrics")
    mcp_servers: list[str] | None = Field(default=None, alias="mcpServers")
    scan_scope: dict[str, Any] | None = Field(default=None, alias="scanScope")
    provenance: dict[str, Any] | None = None
