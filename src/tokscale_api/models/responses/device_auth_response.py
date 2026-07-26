from typing import Annotated

from pydantic import AnyUrl, Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG


@dataclass(config=MODEL_CONFIG)
class DeviceAuthResponse:
    device_code: Annotated[str, Field(alias="deviceCode")]
    user_code: Annotated[str, Field(alias="userCode", pattern=r"^[A-Z]{4}-[A-Z]{4}$")]
    verification_url: Annotated[AnyUrl, Field(alias="verificationUrl")]
    expires_in: Annotated[int, Field(alias="expiresIn")]
    interval: int
