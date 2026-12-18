from collections.abc import Mapping

import httpx2

from tokscale_api.models.exceptions import OAuthError
from tokscale_api.models.user_identity import UserIdentity


class OAuthClient:
    def __init__(
        self,
        client_id: str,
        client_secret: str,
        callback_url: str,
        authorization_url: str,
        token_url: str,
        userinfo_url: str,
        scopes: str,
        username_field: str,
        avatar_url_field: str,
        display_name_field: str = "name",
        allowed_groups: tuple[str, ...] = (),
        groups_field: str | None = None,
        use_github_oauth: bool = False,
    ) -> None:
        self._authorization_url = authorization_url
        self._avatar_url_field = avatar_url_field
        self._callback_url = callback_url
        self._client_id = client_id
        self._client_secret = client_secret
        self._allowed_groups = allowed_groups
        self._display_name_field = display_name_field
        self._groups_field = groups_field
        self._use_github_oauth = use_github_oauth
        self._scopes = scopes
        self._token_url = token_url
        self._username_field = username_field
        self._userinfo_url = userinfo_url

    def authorization_url(self, state: str, code_challenge: str) -> str:
        request = httpx2.Request(
            "GET",
            self._authorization_url,
            params={
                "response_type": "code",
                "client_id": self._client_id,
                "redirect_uri": self._callback_url,
                "scope": self._scopes,
                "state": state,
                "code_challenge": code_challenge,
                "code_challenge_method": "S256",
            },
        )
        return str(request.url)

    async def user_from_code(self, code: str, code_verifier: str) -> UserIdentity:
        try:
            async with httpx2.AsyncClient(timeout=10.0) as client:
                token_response = await client.post(
                    self._token_url,
                    data={
                        "grant_type": "authorization_code",
                        "client_id": self._client_id,
                        "client_secret": self._client_secret,
                        "code": code,
                        "redirect_uri": self._callback_url,
                        "code_verifier": code_verifier,
                    },
                    headers={"Accept": "application/json"},
                )
                token_response.raise_for_status()
                access_token = self._access_token(token_response.json())
                user_response = await client.get(
                    self._userinfo_url,
                    headers={"Accept": "application/json", "Authorization": f"Bearer {access_token}"},
                )
                user_response.raise_for_status()
                data = dict(user_response.json())
                if self._use_github_oauth and (self._groups_field or self._allowed_groups):
                    username = data.get("login")
                    data["groups"] = await self._github_groups(
                        client,
                        access_token,
                        username if isinstance(username, str) else None,
                    )
        except httpx2.HTTPError as error:
            raise OAuthError("OAuth authorization failed") from error

        return self._user_identity(data)

    @staticmethod
    def _access_token(data: Mapping[str, object]) -> str:
        access_token = data.get("access_token")
        if not isinstance(access_token, str) or not access_token:
            raise OAuthError("OAuth authorization did not return an access token")
        return access_token

    def _user_identity(self, data: Mapping[str, object]) -> UserIdentity:
        self._validate_allowed_groups(data)
        username = data.get(self._username_field)
        avatar_url = data.get(self._avatar_url_field)
        display_name = data.get(self._display_name_field)
        if not isinstance(username, str) or not username:
            raise OAuthError(f"OAuth authorization did not return '{self._username_field}'")
        groups = self._extract_groups(data)
        return UserIdentity(
            username=username,
            avatar_url=avatar_url if isinstance(avatar_url, str) else None,
            display_name=display_name.strip() or None if isinstance(display_name, str) else None,
            groups=tuple(groups),
        )

    def _extract_groups(self, data: Mapping[str, object]) -> tuple[str, ...]:
        if not self._groups_field:
            return ()

        claim = self._nested_claim(data, self._groups_field)
        if isinstance(claim, str):
            return (claim.strip(),) if claim.strip() else ()
        if isinstance(claim, list | tuple) and all(isinstance(group, str) for group in claim):
            return tuple(dict.fromkeys(group.strip() for group in claim if group.strip()))
        return ()

    def _validate_allowed_groups(self, data: Mapping[str, object]) -> None:
        if not self._allowed_groups:
            return

        claim = self._nested_claim(data, self._groups_field or "groups")
        if isinstance(claim, str):
            memberships = {claim.strip()} if claim.strip() else set()
        elif isinstance(claim, list | tuple) and all(isinstance(group, str) for group in claim):
            memberships = {group.strip() for group in claim if group.strip()}
        else:
            memberships = set()

        if not memberships.intersection(self._allowed_groups):
            raise OAuthError("OAuth user is not a member of an allowed group")

    async def _github_groups(
        self,
        client: httpx2.AsyncClient,
        access_token: str,
        username: str | None = None,
    ) -> tuple[str, ...]:
        groups: set[str] = set()
        headers = {"Accept": "application/json", "Authorization": f"Bearer {access_token}"}
        try:
            organizations_response = await client.get(
                "https://api.github.com/user/memberships/orgs",
                params={"state": "active", "per_page": 100},
                headers=headers,
            )
            organizations_response.raise_for_status()
            for membership in organizations_response.json():
                if not isinstance(membership, Mapping):
                    continue
                organization = membership.get("organization")
                if isinstance(organization, Mapping):
                    login = organization.get("login")
                    if isinstance(login, str) and login:
                        groups.add(login)

            teams_response = await client.get(
                "https://api.github.com/user/teams",
                params={"per_page": 100},
                headers=headers,
            )
            teams_response.raise_for_status()
            for team in teams_response.json():
                if not isinstance(team, Mapping):
                    continue
                slug = team.get("slug")
                organization = team.get("organization")
                if isinstance(slug, str) and slug and isinstance(organization, Mapping):
                    login = organization.get("login")
                    if isinstance(login, str) and login:
                        groups.add(f"{login}/{slug}")
        except httpx2.HTTPError as error:
            if self._allowed_groups:
                raise OAuthError("Unable to verify OAuth group membership") from error
        if username:
            try:
                public_response = await client.get(
                    f"https://api.github.com/users/{username}/orgs",
                    headers=headers,
                )
                public_response.raise_for_status()
                for organization in public_response.json():
                    if not isinstance(organization, Mapping):
                        continue
                    login = organization.get("login")
                    if isinstance(login, str) and login:
                        groups.add(login)
            except httpx2.HTTPError:
                pass
        return tuple(sorted(groups))

    @staticmethod
    def _nested_claim(data: Mapping[str, object], field: str) -> object:
        value: object = data
        for segment in field.split("."):
            if not isinstance(value, Mapping):
                return None
            value = value.get(segment)
        return value
