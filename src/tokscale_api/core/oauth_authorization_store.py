from tokscale_api.core.database import SessionFactory, utc_datetime
from tokscale_api.models.db import OAuthAuthorizationRow
from tokscale_api.models.oauth_authorization import OAuthAuthorization


class OAuthAuthorizationStore:
    def __init__(self, session_factory: SessionFactory | None = None) -> None:
        self._session_factory = session_factory
        self._authorizations: dict[str, OAuthAuthorization] = {}

    def add(self, authorization: OAuthAuthorization) -> None:
        if self._session_factory is not None:
            with self._session_factory() as session:
                session.merge(
                    OAuthAuthorizationRow(
                        state=authorization.state,
                        device_code=authorization.device_code,
                        code_verifier=authorization.code_verifier,
                        expires_at=authorization.expires_at,
                    )
                )
                session.commit()
            return
        self._authorizations[authorization.state] = authorization

    def pop(self, state: str) -> OAuthAuthorization | None:
        if self._session_factory is not None:
            with self._session_factory() as session:
                row = session.get(OAuthAuthorizationRow, state)
                if row is None:
                    return None
                authorization = OAuthAuthorization(
                    state=row.state,
                    device_code=row.device_code,
                    code_verifier=row.code_verifier,
                    expires_at=utc_datetime(row.expires_at),
                )
                session.delete(row)
                session.commit()
                return authorization
        return self._authorizations.pop(state, None)
