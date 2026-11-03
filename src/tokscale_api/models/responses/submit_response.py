from typing import Annotated

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG
from tokscale_api.models.responses.submit_metrics import SubmitMetrics


@dataclass(config=MODEL_CONFIG)
class SubmitResponse:
    success: bool = True
    submission_id: Annotated[str | None, Field(alias="submissionId")] = None
    username: str | None = None
    metrics: SubmitMetrics | None = None
    mode: str | None = None
    warnings: list[str] | None = None
