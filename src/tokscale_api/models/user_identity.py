from dataclasses import dataclass


@dataclass(frozen=True)
class UserIdentity:
    username: str
    avatar_url: str | None = None
    display_name: str | None = None
    groups: tuple[str, ...] = ()
