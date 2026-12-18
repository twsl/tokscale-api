from typing import Annotated

from pydantic import Field
from pydantic.dataclasses import dataclass

from tokscale_api.models.base import MODEL_CONFIG


@dataclass(config=MODEL_CONFIG)
class LeaderboardStats:
    ranked_users: Annotated[int, Field()]
    total_tokens: Annotated[int, Field()]
    total_cost: Annotated[float, Field()]
