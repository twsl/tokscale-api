from typing import Annotated

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG


@dataclass(config=MODEL_CONFIG)
class LeaderboardEntry:
    rank: int
    username: str
    avatar_url: str | None = None
    total_tokens: Annotated[int, Field(alias="totalTokens")] = 0
    total_cost: Annotated[float, Field(alias="totalCost")] = 0.0
    submission_count: Annotated[int, Field(alias="submissionCount")] = 0
