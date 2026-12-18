from dataclasses import dataclass
import os

from tokscale_api.models.user_identity import UserIdentity


@dataclass(frozen=True)
class Settings:
    base_url: str = "https://tokscale.ai"
    favicon_url: str | None = None
    verification_url: str = "https://tokscale.ai/device"
    bootstrap_token: str | None = None
    bootstrap_user: UserIdentity | None = None
    database_url: str = "sqlite:///tokscale-api.db"
    oauth_authorization_url: str | None = None
    oauth_avatar_url_field: str = "picture"
    oauth_callback_url: str | None = None
    oauth_client_id: str | None = None
    oauth_client_secret: str | None = None
    oauth_groups_allowed: tuple[str, ...] = ()
    oauth_display_name_field: str = "name"
    oauth_groups_field: str | None = None
    oauth_provider_name: str = "OAuth"
    oauth_scopes: str = "openid profile email"
    oauth_token_url: str | None = None
    oauth_username_field: str = "sub"
    oauth_userinfo_url: str | None = None
    require_oauth: bool = True
    use_github_oauth: bool = False
    admin_usernames: tuple[str, ...] = ()
    leaderboard_admin_only: bool = False

    def is_admin(self, username: str | None) -> bool:
        return username is not None and username in self.admin_usernames

    def can_view_leaderboard(self, username: str | None) -> bool:
        return not self.leaderboard_admin_only or self.is_admin(username)

    @classmethod
    def from_environment(cls) -> "Settings":
        base_url = os.getenv("TOKSCALE_API_URL", "https://tokscale.ai").rstrip("/")
        favicon_url = os.getenv("TOKSCALE_FAVICON_URL")
        bootstrap_token = os.getenv("TOKSCALE_BOOTSTRAP_TOKEN")
        bootstrap_username = os.getenv("TOKSCALE_BOOTSTRAP_USERNAME")
        bootstrap_avatar_url = os.getenv("TOKSCALE_BOOTSTRAP_AVATAR_URL")
        bootstrap_display_name = os.getenv("TOKSCALE_BOOTSTRAP_DISPLAY_NAME")
        use_github_oauth = _environment_bool("USE_GITHUB_OAUTH")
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
            raise ValueError("USE_GITHUB_OAUTH requires OAUTH_CLIENT_ID and OAUTH_CLIENT_SECRET")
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
            UserIdentity(
                username=bootstrap_username,
                avatar_url=bootstrap_avatar_url,
                display_name=bootstrap_display_name,
            )
            if bootstrap_username is not None
            else None
        )
        require_oauth_value = os.getenv("REQUIRE_OAUTH", "true")
        if require_oauth_value.lower() not in {"true", "false"}:
            raise ValueError("REQUIRE_OAUTH must be true or false")
        require_oauth = require_oauth_value.lower() == "true"
        oauth_provider_name = os.getenv("OAUTH_PROVIDER_NAME", "OAuth")
        oauth_scopes = os.getenv("OAUTH_SCOPES", "openid profile email")
        oauth_username_field = os.getenv("OAUTH_USERNAME_FIELD", "sub")
        oauth_avatar_url_field = os.getenv("OAUTH_AVATAR_URL_FIELD", "picture")
        oauth_display_name_field = os.getenv("OAUTH_DISPLAY_NAME_FIELD", "name")
        oauth_groups_allowed = tuple(
            group.strip() for group in os.getenv("OAUTH_GROUPS_ALLOWED", "").split(",") if group.strip()
        )
        oauth_groups_field = os.getenv("OAUTH_GROUPS_FIELD", "").strip() or None
        if use_github_oauth:
            oauth_authorization_url = "https://github.com/login/oauth/authorize"
            oauth_avatar_url_field = "avatar_url"
            oauth_display_name_field = "name"
            oauth_provider_name = os.getenv("OAUTH_PROVIDER_NAME", "GitHub")
            oauth_scopes = "read:user user:email"
            if oauth_groups_allowed or oauth_groups_field:
                oauth_scopes = f"{oauth_scopes} read:org"
                oauth_groups_field = oauth_groups_field or "groups"
            oauth_token_url = "https://github.com/login/oauth/access_token"  # noqa: S105
            oauth_username_field = "login"
            oauth_userinfo_url = "https://api.github.com/user"

        return cls(
            base_url=base_url,
            favicon_url=favicon_url,
            verification_url=(
                f"{base_url}/oauth/authorize?user_code={{user_code}}"
                if oauth_client_id is not None
                else f"{base_url}/device"
            ),
            bootstrap_token=bootstrap_token,
            bootstrap_user=bootstrap_user,
            database_url=os.getenv("TOKSCALE_DATABASE_URL", "sqlite:///tokscale-api.db"),
            oauth_authorization_url=oauth_authorization_url,
            oauth_avatar_url_field=oauth_avatar_url_field,
            oauth_callback_url=f"{base_url}/oauth/callback" if oauth_client_id is not None else None,
            oauth_client_id=oauth_client_id,
            oauth_client_secret=oauth_client_secret,
            oauth_groups_allowed=oauth_groups_allowed,
            oauth_display_name_field=oauth_display_name_field,
            oauth_groups_field=oauth_groups_field,
            oauth_provider_name=oauth_provider_name,
            oauth_scopes=oauth_scopes,
            oauth_token_url=oauth_token_url,
            oauth_username_field=oauth_username_field,
            oauth_userinfo_url=oauth_userinfo_url,
            require_oauth=require_oauth,
            use_github_oauth=use_github_oauth,
            admin_usernames=tuple(
                username.strip()
                for username in os.getenv("TOKSCALE_ADMIN_USERNAMES", "").split(",")
                if username.strip()
            ),
            leaderboard_admin_only=_environment_bool("TOKSCALE_LEADERBOARD_ADMIN_ONLY"),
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
