from tokscale_api.core.oauth_authorization import OAuthAuthorization


class OAuthAuthorizationStore:
    def __init__(self) -> None:
        self._authorizations: dict[str, OAuthAuthorization] = {}

    def add(self, authorization: OAuthAuthorization) -> None:
        self._authorizations[authorization.state] = authorization

    def pop(self, state: str) -> OAuthAuthorization | None:
        return self._authorizations.pop(state, None)
