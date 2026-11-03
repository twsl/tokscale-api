from typing import Annotated

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG


@dataclass(config=MODEL_CONFIG)
class LeaderboardEntry:
    rank: int
    username: str
    user_id: Annotated[str | None, Field(alias="userId")] = None
    display_name: Annotated[str | None, Field(alias="displayName")] = None
    avatar_url: str | None = None
    total_tokens: Annotated[int, Field(alias="totalTokens")] = 0
    total_cost: Annotated[float, Field(alias="totalCost")] = 0.0
    submission_count: Annotated[int, Field(alias="submissionCount")] = 0
