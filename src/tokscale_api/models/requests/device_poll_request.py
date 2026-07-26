from typing import Annotated

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG


@dataclass(config=MODEL_CONFIG)
class DevicePollRequest:
    device_code: Annotated[str, Field(alias="deviceCode")]
