from unittest.mock import AsyncMock, Mock

import pytest

from tokscale_api.core.oauth_client import OAuthClient
from tokscale_api.models.exceptions import OAuthError


def _oauth_client(*, allowed_groups: tuple[str, ...] = (), groups_field: str = "groups") -> OAuthClient:
    return OAuthClient(
        client_id="client-id",
        client_secret="client-secret",
        callback_url="https://api.example/oauth/callback",
        authorization_url="https://issuer.example/authorize",
        token_url="https://issuer.example/token",
        userinfo_url="https://issuer.example/userinfo",
        scopes="openid profile groups",
        username_field="preferred_username",
        avatar_url_field="picture",
        display_name_field="name",
        allowed_groups=allowed_groups,
        groups_field=groups_field,
    )


def test_oauth_group_gate_is_disabled_by_default() -> None:
    client = _oauth_client()

    identity = client._user_identity({"preferred_username": "alice", "name": "Alice"})

    assert identity.username == "alice"


def test_oauth_identity_includes_groups_for_aggregation() -> None:
    client = _oauth_client(groups_field="realm_access.roles")

    identity = client._user_identity(
        {
            "preferred_username": "alice",
            "name": "Alice",
            "realm_access": {"roles": ["engineering", "platform"]},
        }
    )

    assert identity.groups == ("engineering", "platform")


def test_oauth_group_gate_accepts_matching_group_claim() -> None:
    client = _oauth_client(allowed_groups=("engineering", "platform"))

    identity = client._user_identity(
        {
            "preferred_username": "alice",
            "name": "Alice",
            "groups": ["engineering", "contractors"],
        }
    )

    assert identity.username == "alice"


def test_oauth_group_gate_accepts_string_claim() -> None:
    client = _oauth_client(allowed_groups=("engineering",))

    identity = client._user_identity({"preferred_username": "alice", "name": "Alice", "groups": "engineering"})

    assert identity.username == "alice"


@pytest.mark.parametrize(
    ("data", "groups_field"),
    [
        ({"preferred_username": "bob", "groups": ["sales"]}, "groups"),
        ({"preferred_username": "bob"}, "groups"),
        ({"preferred_username": "bob", "groups": "engineering"}, "realm_access.roles"),
        ({"preferred_username": "bob", "realm_access": {"roles": ["engineering", 42]}}, "realm_access.roles"),
    ],
)
def test_oauth_group_gate_rejects_missing_or_unmatched_claim(data: dict[str, object], groups_field: str) -> None:
    client = _oauth_client(allowed_groups=("engineering",), groups_field=groups_field)

    with pytest.raises(OAuthError, match="not a member"):
        client._user_identity(data)


@pytest.mark.asyncio
async def test_github_groups_include_organizations_and_teams() -> None:
    client = _oauth_client(allowed_groups=("acme", "acme/platform"))
    client._use_github_oauth = True
    client._groups_field = "groups"

    organizations_response = Mock()
    organizations_response.json.return_value = [
        {"state": "active", "organization": {"login": "acme"}},
    ]
    organizations_response.raise_for_status = Mock()
    teams_response = Mock()
    teams_response.json.return_value = [
        {"slug": "platform", "organization": {"login": "acme"}},
    ]
    teams_response.raise_for_status = Mock()
    github_client = Mock()
    github_client.get = AsyncMock(side_effect=[organizations_response, teams_response])

    groups = await client._github_groups(github_client, "github-token")

    assert groups == ("acme", "acme/platform")


@pytest.mark.asyncio
async def test_github_groups_fallback_includes_public_organizations() -> None:
    client = _oauth_client()
    client._use_github_oauth = True
    client._groups_field = "groups"

    organizations_response = Mock()
    organizations_response.json.return_value = []
    organizations_response.raise_for_status = Mock()
    teams_response = Mock()
    teams_response.json.return_value = []
    teams_response.raise_for_status = Mock()
    public_organizations_response = Mock()
    public_organizations_response.json.return_value = [{"login": "wisber"}]
    public_organizations_response.raise_for_status = Mock()
    github_client = Mock()
    github_client.get = AsyncMock(side_effect=[organizations_response, teams_response, public_organizations_response])

    groups = await client._github_groups(github_client, "github-token", "twsl")

    assert groups == ("wisber",)


def test_oauth_group_gate_supports_nested_claim() -> None:
    client = _oauth_client(allowed_groups=("engineering",), groups_field="realm_access.roles")

    identity = client._user_identity(
        {
            "preferred_username": "alice",
            "realm_access": {"roles": ["engineering", "platform"]},
        }
    )

    assert identity.username == "alice"
