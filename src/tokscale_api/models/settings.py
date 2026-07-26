from dataclasses import dataclass
import os

from tokscale_api.core.user_identity import UserIdentity


@dataclass(frozen=True)
class Settings:
    verification_url: str
    bootstrap_token: str | None
    bootstrap_user: UserIdentity | None

    @classmethod
    def from_environment(cls) -> "Settings":
        base_url = os.getenv("TOKSCALE_API_URL", "https://tokscale.ai").rstrip("/")
        bootstrap_token = os.getenv("TOKSCALE_BOOTSTRAP_TOKEN")
        bootstrap_username = os.getenv("TOKSCALE_BOOTSTRAP_USERNAME")
        bootstrap_avatar_url = os.getenv("TOKSCALE_BOOTSTRAP_AVATAR_URL")

        if (bootstrap_token is None) != (bootstrap_username is None):
            raise ValueError("TOKSCALE_BOOTSTRAP_TOKEN and TOKSCALE_BOOTSTRAP_USERNAME must be configured together")

        bootstrap_user = (
            UserIdentity(username=bootstrap_username, avatar_url=bootstrap_avatar_url)
            if bootstrap_username is not None
            else None
        )
        return cls(
            verification_url=f"{base_url}/device",
            bootstrap_token=bootstrap_token,
            bootstrap_user=bootstrap_user,
        )
