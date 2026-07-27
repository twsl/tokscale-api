from secrets import token_urlsafe

from sqlalchemy import select

from tokscale_api.core.database import SessionFactory
from tokscale_api.models.db import ApiTokenRow
from tokscale_api.models.user_identity import UserIdentity


class TokenStore:
    def __init__(self, session_factory: SessionFactory | None = None) -> None:
        self._session_factory = session_factory
        self._tokens: dict[str, UserIdentity] = {}

    def add(self, token: str, user: UserIdentity) -> None:
        if not token.startswith("tt_"):
            raise ValueError("API tokens must start with 'tt_'")
        if self._session_factory is not None:
            with self._session_factory() as session:
                row = session.get(ApiTokenRow, token)
                if row is None:
                    row = ApiTokenRow(token=token, username=user.username, avatar_url=user.avatar_url)
                    session.add(row)
                else:
                    row.username = user.username
                    row.avatar_url = user.avatar_url
                session.commit()
            return
        self._tokens[token] = user

    def issue(self, user: UserIdentity) -> str:
        token = f"tt_{token_urlsafe(24)}"
        self.add(token, user)
        return token

    def get(self, token: str) -> UserIdentity | None:
        if self._session_factory is not None:
            with self._session_factory() as session:
                row = session.get(ApiTokenRow, token)
                if row is None:
                    return None
                return UserIdentity(username=row.username, avatar_url=row.avatar_url)
        return self._tokens.get(token)

    def get_by_username(self, username: str) -> UserIdentity | None:
        if self._session_factory is not None:
            with self._session_factory() as session:
                stmt = select(ApiTokenRow).where(ApiTokenRow.username == username).limit(1)
                row = session.execute(stmt).scalar_one_or_none()
                if row is None:
                    return None
                return UserIdentity(username=row.username, avatar_url=row.avatar_url)
        for user in self._tokens.values():
            if user.username == username:
                return user
        return None
