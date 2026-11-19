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
    ) -> None:
        self._authorization_url = authorization_url
        self._avatar_url_field = avatar_url_field
        self._callback_url = callback_url
        self._client_id = client_id
        self._client_secret = client_secret
        self._display_name_field = display_name_field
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
        except httpx2.HTTPError as error:
            raise OAuthError("OAuth authorization failed") from error

        return self._user_identity(user_response.json())

    @staticmethod
    def _access_token(data: Mapping[str, object]) -> str:
        access_token = data.get("access_token")
        if not isinstance(access_token, str) or not access_token:
            raise OAuthError("OAuth authorization did not return an access token")
        return access_token

    def _user_identity(self, data: Mapping[str, object]) -> UserIdentity:
        username = data.get(self._username_field)
        avatar_url = data.get(self._avatar_url_field)
        display_name = data.get(self._display_name_field)
        if not isinstance(username, str) or not username:
            raise OAuthError(f"OAuth authorization did not return '{self._username_field}'")
        return UserIdentity(
            username=username,
            avatar_url=avatar_url if isinstance(avatar_url, str) else None,
            display_name=display_name.strip() or None if isinstance(display_name, str) else None,
        )
