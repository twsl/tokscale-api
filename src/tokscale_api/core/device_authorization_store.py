from tokscale_api.core.database import SessionFactory, utc_datetime
from tokscale_api.models.db import DeviceAuthorizationRow
from tokscale_api.models.device_authorization import DeviceAuthorization
from tokscale_api.models.user_identity import UserIdentity


class DeviceAuthorizationStore:
    def __init__(self, session_factory: SessionFactory | None = None) -> None:
        self._session_factory = session_factory
        self._authorizations: dict[str, DeviceAuthorization] = {}

    def add(self, authorization: DeviceAuthorization) -> None:
        if self._session_factory is not None:
            with self._session_factory() as session:
                session.merge(self._row_from_authorization(authorization))
                session.commit()
            return
        self._authorizations[authorization.device_code] = authorization

    def get(self, device_code: str) -> DeviceAuthorization | None:
        if self._session_factory is not None:
            with self._session_factory() as session:
                row = session.get(DeviceAuthorizationRow, device_code)
                if row is None:
                    return None
                return self._authorization_from_row(row)
        return self._authorizations.get(device_code)

    def get_by_user_code(self, user_code: str) -> DeviceAuthorization | None:
        if self._session_factory is not None:
            with self._session_factory() as session:
                row = session.query(DeviceAuthorizationRow).filter_by(user_code=user_code).one_or_none()
                if row is None:
                    return None
                return self._authorization_from_row(row)
        return next(
            (authorization for authorization in self._authorizations.values() if authorization.user_code == user_code),
            None,
        )

    def approve(self, device_code: str, user: UserIdentity) -> None:
        if self._session_factory is not None:
            with self._session_factory() as session:
                row = session.get(DeviceAuthorizationRow, device_code)
                if row is None:
                    return
                row.username = user.username
                row.avatar_url = user.avatar_url
                row.display_name = user.display_name
                row.groups = list(user.groups)
                session.commit()
            return
        authorization = self._authorizations.get(device_code)
        if authorization is not None:
            authorization.user = user

    def set_token(self, device_code: str, token: str) -> None:
        if self._session_factory is not None:
            with self._session_factory() as session:
                row = session.get(DeviceAuthorizationRow, device_code)
                if row is None:
                    return
                row.token = token
                session.commit()
            return
        authorization = self._authorizations.get(device_code)
        if authorization is not None:
            authorization.token = token

    @staticmethod
    def _row_from_authorization(authorization: DeviceAuthorization) -> DeviceAuthorizationRow:
        return DeviceAuthorizationRow(
            device_code=authorization.device_code,
            user_code=authorization.user_code,
            device_name=authorization.device_name,
            expires_at=authorization.expires_at,
            interval=authorization.interval,
            username=authorization.user.username if authorization.user is not None else None,
            avatar_url=authorization.user.avatar_url if authorization.user is not None else None,
            display_name=authorization.user.display_name if authorization.user is not None else None,
            groups=list(authorization.user.groups) if authorization.user is not None else None,
            token=authorization.token,
        )

    @staticmethod
    def _authorization_from_row(row: DeviceAuthorizationRow) -> DeviceAuthorization:
        user = (
            UserIdentity(
                username=row.username,
                avatar_url=row.avatar_url,
                display_name=row.display_name,
                groups=tuple(row.groups or ()),
            )
            if row.username is not None
            else None
        )
        return DeviceAuthorization(
            device_code=row.device_code,
            user_code=row.user_code,
            device_name=row.device_name,
            expires_at=utc_datetime(row.expires_at),
            interval=row.interval,
            user=user,
            token=row.token,
        )
