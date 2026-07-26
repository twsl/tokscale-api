from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG


@dataclass(config=MODEL_CONFIG)
class ErrorResponse:
    error: str
