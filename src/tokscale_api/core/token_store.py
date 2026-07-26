from secrets import token_urlsafe

from tokscale_api.models.user_identity import UserIdentity


class TokenStore:
    def __init__(self) -> None:
        self._tokens: dict[str, UserIdentity] = {}

    def add(self, token: str, user: UserIdentity) -> None:
        if not token.startswith("tt_"):
            raise ValueError("API tokens must start with 'tt_'")
        self._tokens[token] = user

    def issue(self, user: UserIdentity) -> str:
        token = f"tt_{token_urlsafe(24)}"
        self._tokens[token] = user
        return token

    def get(self, token: str) -> UserIdentity | None:
        return self._tokens.get(token)
