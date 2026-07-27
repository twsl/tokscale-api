from base64 import urlsafe_b64encode
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe

from tokscale_api.core.auth_service import AuthService
from tokscale_api.core.device_authorization_store import DeviceAuthorizationStore
from tokscale_api.core.oauth_authorization_store import OAuthAuthorizationStore
from tokscale_api.core.oauth_client import OAuthClient
from tokscale_api.models.exceptions import DeviceCodeError, OAuthError
from tokscale_api.models.oauth_authorization import OAuthAuthorization


class OAuthService:
    def __init__(
        self,
        auth_service: AuthService,
        device_authorizations: DeviceAuthorizationStore,
        oauth_client: OAuthClient,
        authorizations: OAuthAuthorizationStore | None = None,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self._auth_service = auth_service
        self._authorizations = authorizations or OAuthAuthorizationStore()
        self._device_authorizations = device_authorizations
        self._oauth_client = oauth_client
        self._now = now or (lambda: datetime.now(UTC))

    def begin_authorization(self, user_code: str) -> str:
        device_authorization = self._device_authorizations.get_by_user_code(user_code)
        if device_authorization is None or device_authorization.expires_at <= self._now():
            raise DeviceCodeError("Invalid or expired user code")

        code_verifier = token_urlsafe(64)
        state = token_urlsafe(32)
        self._authorizations.add(
            OAuthAuthorization(
                state=state,
                device_code=device_authorization.device_code,
                code_verifier=code_verifier,
                expires_at=min(device_authorization.expires_at, self._now() + timedelta(minutes=10)),
            )
        )
        return self._oauth_client.authorization_url(state=state, code_challenge=self._code_challenge(code_verifier))

    def begin_direct_authorization(self) -> str:
        code_verifier = token_urlsafe(64)
        state = token_urlsafe(32)
        self._authorizations.add(
            OAuthAuthorization(
                state=state,
                code_verifier=code_verifier,
                expires_at=self._now() + timedelta(minutes=10),
            )
        )
        return self._oauth_client.authorization_url(state=state, code_challenge=self._code_challenge(code_verifier))

    async def complete_authorization(self, code: str, state: str) -> str:
        authorization = self._authorizations.pop(state)
        if authorization is None or authorization.expires_at <= self._now():
            raise OAuthError("OAuth authorization is invalid or expired")
        if authorization.device_code is None:
            raise OAuthError("OAuth authorization is missing device code")

        device_authorization = self._device_authorizations.get(authorization.device_code)
        if device_authorization is None:
            raise OAuthError("OAuth device authorization no longer exists")

        user = await self._oauth_client.user_from_code(code, authorization.code_verifier)
        self._auth_service.approve_device_authorization(authorization.device_code, user)
        return device_authorization.user_code

    async def complete_authorization_with_token(self, code: str, state: str) -> tuple[str | None, str]:
        authorization = self._authorizations.pop(state)
        if authorization is None or authorization.expires_at <= self._now():
            raise OAuthError("OAuth authorization is invalid or expired")

        user = await self._oauth_client.user_from_code(code, authorization.code_verifier)

        # Direct OAuth login (no device code)
        if authorization.device_code is None:
            token = self._auth_service.create_token_for_user(user)
            return None, token

        # Device flow OAuth login
        device_authorization = self._device_authorizations.get(authorization.device_code)
        if device_authorization is None:
            raise OAuthError("OAuth device authorization no longer exists")

        self._auth_service.approve_device_authorization(authorization.device_code, user)

        # Poll to get the token
        poll_response = self._auth_service.poll_device_authorization(authorization.device_code)
        if poll_response.status != "complete" or poll_response.token is None:
            raise OAuthError("Failed to obtain authentication token")

        return device_authorization.user_code, poll_response.token

    @staticmethod
    def _code_challenge(code_verifier: str) -> str:
        digest = sha256(code_verifier.encode()).digest()
        return urlsafe_b64encode(digest).rstrip(b"=").decode()
