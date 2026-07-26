from dataclasses import dataclass


@dataclass(frozen=True)
class UserIdentity:
    username: str
    avatar_url: str | None = None
