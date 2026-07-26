from typing import Annotated

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG


@dataclass(config=MODEL_CONFIG)
class SubmitDevice:
    id: Annotated[str, Field(max_length=96, pattern=r"^[a-zA-Z0-9._:-]+$")]
    name: str | None = Field(default=None, max_length=120)
