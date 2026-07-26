import pytest

from tokscale_api.core import Settings


def test_github_oauth_uses_default_provider_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("use_github_oauth", "true")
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
