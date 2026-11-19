from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from secrets import choice, token_urlsafe
from string import ascii_uppercase

from pydantic import AnyUrl

from tokscale_api.core.device_authorization_store import DeviceAuthorizationStore
from tokscale_api.core.token_store import TokenStore
from tokscale_api.models.device_authorization import DeviceAuthorization
from tokscale_api.models.exceptions import AuthenticationError, DeviceCodeError
from tokscale_api.models.responses import DeviceAuthResponse, DevicePollResponse, TokenValidationResponse, UserInfo
from tokscale_api.models.user_identity import UserIdentity


class AuthService:
    def __init__(
        self,
        token_store: TokenStore,
        device_authorizations: DeviceAuthorizationStore,
        verification_url: str,
        now: Callable[[], datetime] | None = None,
        expires_in: int = 1800,
        interval: int = 5,
    ) -> None:
        self._device_authorizations = device_authorizations
        self._expires_in = expires_in
        self._interval = interval
        self._now = now or (lambda: datetime.now(UTC))
        self._token_store = token_store
        self._verification_url = verification_url

    def initiate_device_authorization(self, device_name: str) -> DeviceAuthResponse:
        authorization = DeviceAuthorization(
            device_code=f"dc_{token_urlsafe(24)}",
            user_code=self._user_code(),
            device_name=device_name,
            expires_at=self._now() + timedelta(seconds=self._expires_in),
            interval=self._interval,
        )
        self._device_authorizations.add(authorization)
        return DeviceAuthResponse(
            device_code=authorization.device_code,
            user_code=authorization.user_code,
            verification_url=AnyUrl(self._verification_url.format(user_code=authorization.user_code)),
            expires_in=self._expires_in,
            interval=self._interval,
        )

    def poll_device_authorization(self, device_code: str) -> DevicePollResponse:
        authorization = self._device_authorizations.get(device_code)
        if authorization is None:
            raise DeviceCodeError("Invalid or expired device code")
        if authorization.expires_at <= self._now():
            return DevicePollResponse(status="expired", error="Device code expired")
        if authorization.user is None:
            return DevicePollResponse(status="pending")
        if authorization.token is None:
            authorization.token = self._token_store.issue(authorization.user)
            self._device_authorizations.set_token(device_code, authorization.token)
        return DevicePollResponse(
            status="complete",
            token=authorization.token,
            user=self._user_info(authorization.user),
        )

    def approve_device_authorization(self, device_code: str, user: UserIdentity) -> None:
        authorization = self._device_authorizations.get(device_code)
        if authorization is None or authorization.expires_at <= self._now():
            raise DeviceCodeError("Invalid or expired device code")
        self._device_authorizations.approve(device_code, user)

    def create_token_for_user(self, user: UserIdentity, name: str = "CI token") -> str:
        return self._token_store.issue(user, name)

    def get_token_metadata(self, token: str) -> dict[str, str | datetime | None] | None:
        return self._token_store.get_metadata(token)

    def list_tokens_for_user(self, username: str) -> list[dict[str, str | datetime | None]]:
        return self._token_store.list_for_user(username)

    def revoke_token_for_user(self, username: str, token_id: str) -> bool:
        return self._token_store.revoke_for_user(username, token_id)

    def validate_token(self, token: str) -> TokenValidationResponse:
        user = self.authenticate_token(token)
        return TokenValidationResponse(user=self._user_info(user))

    def authenticate_token(self, token: str) -> UserIdentity:
        user = self._token_store.get(token)
        if user is None:
            raise AuthenticationError("Invalid or expired token")
        return user

    @property
    def device_authorizations(self) -> DeviceAuthorizationStore:
        return self._device_authorizations

    @staticmethod
    def _user_code() -> str:
        characters = "".join(choice(ascii_uppercase) for _ in range(8))
        return f"{characters[:4]}-{characters[4:]}"

    @staticmethod
    def _user_info(user: UserIdentity) -> UserInfo:
        avatar_url = AnyUrl(user.avatar_url) if user.avatar_url is not None else None
        return UserInfo(username=user.username, avatar_url=avatar_url, display_name=user.display_name)
