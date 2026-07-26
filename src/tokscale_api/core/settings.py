from dataclasses import dataclass
import os

from tokscale_api.models.user_identity import UserIdentity


@dataclass(frozen=True)
class Settings:
    verification_url: str
    bootstrap_token: str | None
    bootstrap_user: UserIdentity | None
    database_url: str = "sqlite:///tokscale-api.db"
    oauth_authorization_url: str | None = None
    oauth_avatar_url_field: str = "picture"
    oauth_callback_url: str | None = None
    oauth_client_id: str | None = None
    oauth_client_secret: str | None = None
    oauth_scopes: str = "openid profile email"
    oauth_token_url: str | None = None
    oauth_username_field: str = "sub"
    oauth_userinfo_url: str | None = None
    use_github_oauth: bool = False

    @classmethod
    def from_environment(cls) -> "Settings":
        base_url = os.getenv("TOKSCALE_API_URL", "https://tokscale.ai").rstrip("/")
        bootstrap_token = os.getenv("TOKSCALE_BOOTSTRAP_TOKEN")
        bootstrap_username = os.getenv("TOKSCALE_BOOTSTRAP_USERNAME")
        bootstrap_avatar_url = os.getenv("TOKSCALE_BOOTSTRAP_AVATAR_URL")
        use_github_oauth = _environment_bool("use_github_oauth", "USE_GITHUB_OAUTH")
        oauth_client_id = os.getenv("OAUTH_CLIENT_ID")
        oauth_client_secret = os.getenv("OAUTH_CLIENT_SECRET")
        oauth_authorization_url = os.getenv("OAUTH_AUTHORIZATION_URL")
        oauth_token_url = os.getenv("OAUTH_TOKEN_URL")
        oauth_userinfo_url = os.getenv("OAUTH_USERINFO_URL")

        if (bootstrap_token is None) != (bootstrap_username is None):
            raise ValueError("TOKSCALE_BOOTSTRAP_TOKEN and TOKSCALE_BOOTSTRAP_USERNAME must be configured together")
        if (oauth_client_id is None) != (oauth_client_secret is None):
            raise ValueError("OAUTH_CLIENT_ID and OAUTH_CLIENT_SECRET must be configured together")
        if use_github_oauth and oauth_client_id is None:
            raise ValueError("use_github_oauth requires OAUTH_CLIENT_ID and OAUTH_CLIENT_SECRET")
        if oauth_client_id is not None and not use_github_oauth:
            missing = [
                name
                for name, value in {
                    "OAUTH_AUTHORIZATION_URL": oauth_authorization_url,
                    "OAUTH_TOKEN_URL": oauth_token_url,
                    "OAUTH_USERINFO_URL": oauth_userinfo_url,
                }.items()
                if value is None
            ]
            if missing:
                raise ValueError(f"Generic OAuth requires {', '.join(missing)}")

        bootstrap_user = (
            UserIdentity(username=bootstrap_username, avatar_url=bootstrap_avatar_url)
            if bootstrap_username is not None
            else None
        )
        return cls(
            verification_url=(
                f"{base_url}/oauth/authorize?user_code={{user_code}}"
                if oauth_client_id is not None
                else f"{base_url}/device"
            ),
            bootstrap_token=bootstrap_token,
            bootstrap_user=bootstrap_user,
            database_url=os.getenv("TOKSCALE_DATABASE_URL", "sqlite:///tokscale-api.db"),
            oauth_authorization_url=(
                "https://github.com/login/oauth/authorize" if use_github_oauth else oauth_authorization_url
            ),
            oauth_avatar_url_field=(
                "avatar_url" if use_github_oauth else os.getenv("OAUTH_AVATAR_URL_FIELD", "picture")
            ),
            oauth_callback_url=f"{base_url}/oauth/callback" if oauth_client_id is not None else None,
            oauth_client_id=oauth_client_id,
            oauth_client_secret=oauth_client_secret,
            oauth_scopes=(
                "read:user user:email" if use_github_oauth else os.getenv("OAUTH_SCOPES", "openid profile email")
            ),
            oauth_token_url=("https://github.com/login/oauth/access_token" if use_github_oauth else oauth_token_url),
            oauth_username_field=("login" if use_github_oauth else os.getenv("OAUTH_USERNAME_FIELD", "sub")),
            oauth_userinfo_url=("https://api.github.com/user" if use_github_oauth else oauth_userinfo_url),
            use_github_oauth=use_github_oauth,
        )


def _environment_bool(*names: str) -> bool:
    value = "false"
    for name in names:
        configured_value = os.getenv(name)
        if configured_value is not None:
            value = configured_value
            break
    if value.lower() not in {"true", "false"}:
        raise ValueError(f"{names[0]} must be true or false")
    return value.lower() == "true"
