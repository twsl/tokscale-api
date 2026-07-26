from tokscale_api.models.device_authorization import DeviceAuthorization


class DeviceAuthorizationStore:
    def __init__(self) -> None:
        self._authorizations: dict[str, DeviceAuthorization] = {}

    def add(self, authorization: DeviceAuthorization) -> None:
        self._authorizations[authorization.device_code] = authorization

    def get(self, device_code: str) -> DeviceAuthorization | None:
        return self._authorizations.get(device_code)

    def get_by_user_code(self, user_code: str) -> DeviceAuthorization | None:
        return next(
            (authorization for authorization in self._authorizations.values() if authorization.user_code == user_code),
            None,
        )
