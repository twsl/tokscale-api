from typing import Annotated, Literal

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG
from tokscale_api.models.responses.user_info import UserInfo


@dataclass(config=MODEL_CONFIG)
class DevicePollResponse:
    status: Literal["pending", "complete", "expired"]
    token: str | None = None
    user: UserInfo | None = None
    error: str | None = None
