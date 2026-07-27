from typing import Annotated

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG


@dataclass(config=MODEL_CONFIG)
class LeaderboardStats:
    ranked_users: Annotated[int, Field(alias="rankedUsers")]
    total_tokens: Annotated[int, Field(alias="totalTokens")]
    total_cost: Annotated[float, Field(alias="totalCost")]
