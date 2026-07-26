from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG
from tokscale_api.models.responses.user_info import UserInfo


@dataclass(config=MODEL_CONFIG)
class TokenValidationResponse:
    user: UserInfo
