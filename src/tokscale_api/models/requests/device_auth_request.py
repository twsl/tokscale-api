from typing import Annotated

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG


@dataclass(config=MODEL_CONFIG)
class DeviceAuthRequest:
    device_name: Annotated[str, Field(alias="deviceName", max_length=120)]


@dataclass(config=MODEL_CONFIG)
class DeviceAuthorizeRequest:
    user_code: Annotated[str, Field(alias="userCode", min_length=1, max_length=20)]
