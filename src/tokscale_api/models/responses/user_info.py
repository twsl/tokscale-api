from typing import Annotated

from pydantic import AnyUrl, Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG


@dataclass(config=MODEL_CONFIG)
class UserInfo:
    username: str
    avatar_url: Annotated[AnyUrl | None, Field(alias="avatarUrl")] = None
    display_name: Annotated[str | None, Field(alias="displayName")] = None
