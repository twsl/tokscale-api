import pytest

from tokscale_api.core import Settings


@pytest.fixture(autouse=True)
def _clear_settings_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "OAUTH_AUTHORIZATION_URL",
        "OAUTH_AVATAR_URL_FIELD",
        "OAUTH_GROUPS_ALLOWED",
        "OAUTH_CLIENT_ID",
        "OAUTH_CLIENT_SECRET",
        "OAUTH_GROUPS_FIELD",
        "OAUTH_GROUPS_ALLOWED",
        "OAUTH_PROVIDER_NAME",
        "OAUTH_SCOPES",
        "OAUTH_TOKEN_URL",
        "OAUTH_USERINFO_URL",
        "OAUTH_USERNAME_FIELD",
        "REQUIRE_OAUTH",
        "TOKSCALE_API_URL",
        "TOKSCALE_BOOTSTRAP_AVATAR_URL",
        "TOKSCALE_BOOTSTRAP_TOKEN",
        "TOKSCALE_BOOTSTRAP_USERNAME",
        "TOKSCALE_ADMIN_USERNAMES",
        "TOKSCALE_DATABASE_URL",
        "TOKSCALE_FAVICON_URL",
        "TOKSCALE_LEADERBOARD_ADMIN_ONLY",
        "USE_GITHUB_OAUTH",
    ):
        monkeypatch.delenv(name, raising=False)


def test_require_oauth_defaults_to_true(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("REQUIRE_OAUTH", raising=False)

    settings = Settings.from_environment()

    assert settings.require_oauth is True


def test_require_oauth_can_be_disabled_via_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REQUIRE_OAUTH", "false")

    settings = Settings.from_environment()

    assert settings.require_oauth is False


def test_leaderboard_admin_only_defaults_to_false() -> None:
    settings = Settings.from_environment()

    assert settings.leaderboard_admin_only is False
    assert settings.can_view_leaderboard("alice") is True


def test_leaderboard_admin_only_uses_configured_admin_usernames(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TOKSCALE_LEADERBOARD_ADMIN_ONLY", "true")
    monkeypatch.setenv("TOKSCALE_ADMIN_USERNAMES", "alice, bob ")

    settings = Settings.from_environment()

    assert settings.leaderboard_admin_only is True
    assert settings.can_view_leaderboard("alice") is True
    assert settings.can_view_leaderboard("bob") is True
    assert settings.can_view_leaderboard("charlie") is False


def test_github_oauth_uses_default_provider_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("USE_GITHUB_OAUTH", "true")
    monkeypatch.setenv("OAUTH_CLIENT_ID", "github-client-id")
    monkeypatch.setenv("OAUTH_CLIENT_SECRET", "github-client-secret")
    monkeypatch.setenv("TOKSCALE_API_URL", "https://api.example")

    settings = Settings.from_environment()

    assert settings.oauth_authorization_url == "https://github.com/login/oauth/authorize"
    assert settings.oauth_token_url == "https://github.com/login/oauth/access_token"  # noqa: S105
    assert settings.oauth_userinfo_url == "https://api.github.com/user"
    assert settings.oauth_username_field == "login"
    assert settings.oauth_avatar_url_field == "avatar_url"
    assert settings.verification_url == "https://api.example/oauth/authorize?user_code={user_code}"


def test_generic_oauth_groups_field_does_not_enable_restriction(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OAUTH_CLIENT_ID", "client-id")
    monkeypatch.setenv("OAUTH_CLIENT_SECRET", "client-secret")
    monkeypatch.setenv("OAUTH_AUTHORIZATION_URL", "https://issuer.example/authorize")
    monkeypatch.setenv("OAUTH_TOKEN_URL", "https://issuer.example/token")
    monkeypatch.setenv("OAUTH_USERINFO_URL", "https://issuer.example/userinfo")
    monkeypatch.setenv("OAUTH_GROUPS_FIELD", "realm_access.roles")

    settings = Settings.from_environment()

    assert settings.oauth_groups_field == "realm_access.roles"
    assert settings.oauth_groups_allowed == ()


def test_github_oauth_group_configuration_requests_read_org(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("USE_GITHUB_OAUTH", "true")
    monkeypatch.setenv("OAUTH_CLIENT_ID", "github-client-id")
    monkeypatch.setenv("OAUTH_CLIENT_SECRET", "github-client-secret")
    monkeypatch.setenv("OAUTH_GROUPS_FIELD", "groups")
    monkeypatch.setenv("OAUTH_GROUPS_ALLOWED", "acme,acme/platform")

    settings = Settings.from_environment()

    assert settings.oauth_scopes == "read:user user:email read:org"
    assert settings.oauth_groups_field == "groups"
    assert settings.oauth_groups_allowed == ("acme", "acme/platform")


def test_generic_oauth_requires_provider_endpoints(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OAUTH_CLIENT_ID", "client-id")
    monkeypatch.setenv("OAUTH_CLIENT_SECRET", "client-secret")

    with pytest.raises(ValueError, match="OAUTH_AUTHORIZATION_URL"):
        Settings.from_environment()


def test_generic_oauth_loads_provider_endpoints(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OAUTH_CLIENT_ID", "client-id")
    monkeypatch.setenv("OAUTH_CLIENT_SECRET", "client-secret")
    monkeypatch.setenv("OAUTH_AUTHORIZATION_URL", "https://issuer.example/authorize")
    monkeypatch.setenv("OAUTH_TOKEN_URL", "https://issuer.example/token")
    monkeypatch.setenv("OAUTH_USERINFO_URL", "https://issuer.example/userinfo")
    monkeypatch.setenv("OAUTH_USERNAME_FIELD", "preferred_username")
    monkeypatch.setenv("OAUTH_AVATAR_URL_FIELD", "avatar")

    settings = Settings.from_environment()

    assert settings.oauth_authorization_url == "https://issuer.example/authorize"
    assert settings.oauth_token_url == "https://issuer.example/token"  # noqa: S105
    assert settings.oauth_userinfo_url == "https://issuer.example/userinfo"
    assert settings.oauth_username_field == "preferred_username"
    assert settings.oauth_avatar_url_field == "avatar"


def test_generic_oauth_loads_group_allowlist(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OAUTH_CLIENT_ID", "client-id")
    monkeypatch.setenv("OAUTH_CLIENT_SECRET", "client-secret")
    monkeypatch.setenv("OAUTH_AUTHORIZATION_URL", "https://issuer.example/authorize")
    monkeypatch.setenv("OAUTH_TOKEN_URL", "https://issuer.example/token")
    monkeypatch.setenv("OAUTH_USERINFO_URL", "https://issuer.example/userinfo")
    monkeypatch.setenv("OAUTH_GROUPS_ALLOWED", "engineering, platform")
    monkeypatch.setenv("OAUTH_GROUPS_FIELD", "realm_access.roles")

    settings = Settings.from_environment()

    assert settings.oauth_groups_allowed == ("engineering", "platform")
    assert settings.oauth_groups_field == "realm_access.roles"
