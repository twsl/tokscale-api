from datetime import datetime
from secrets import token_urlsafe
from uuid import uuid4

from sqlalchemy import select

from tokscale_api.core.database import SessionFactory, utc_now
from tokscale_api.models.db import ApiTokenMetadataRow, ApiTokenRow
from tokscale_api.models.user_identity import UserIdentity


class TokenStore:
    def __init__(self, session_factory: SessionFactory | None = None) -> None:
        self._session_factory = session_factory
        self._tokens: dict[str, UserIdentity] = {}
        self._metadata: dict[str, dict[str, str | datetime | None]] = {}
        self._managed_tokens: set[str] = set()

    def add(self, token: str, user: UserIdentity, name: str = "API token", managed: bool = False) -> None:
        if not token.startswith("tt_"):
            raise ValueError("API tokens must start with 'tt_'")
        if self._session_factory is not None:
            with self._session_factory() as session:
                row = session.get(ApiTokenRow, token)
                if row is None:
                    row = ApiTokenRow(
                        token=token,
                        username=user.username,
                        avatar_url=user.avatar_url,
                        display_name=user.display_name,
                        groups=list(user.groups),
                    )
                    session.add(row)
                else:
                    row.username = user.username
                    row.avatar_url = user.avatar_url
                    row.display_name = user.display_name
                    row.groups = list(user.groups)
                metadata = session.get(ApiTokenMetadataRow, token)
                if metadata is None:
                    session.add(
                        ApiTokenMetadataRow(
                            token=token,
                            token_id=str(uuid4()),
                            name=name,
                            managed=managed,
                            created_at=utc_now(),
                        )
                    )
                elif name != "API token":
                    metadata.name = name
                session.commit()
            return
        self._tokens[token] = user
        if token not in self._metadata:
            self._metadata[token] = {
                "id": str(uuid4()),
                "name": name,
                "createdAt": utc_now(),
                "lastUsedAt": None,
            }
        elif name != "API token":
            self._metadata[token]["name"] = name
        if managed:
            self._managed_tokens.add(token)

    def issue(self, user: UserIdentity, name: str = "CI token") -> str:
        token = f"tt_{token_urlsafe(24)}"
        self.add(token, user, name, managed=True)
        return token

    def list_for_user(self, username: str) -> list[dict[str, str | datetime | None]]:
        if self._session_factory is not None:
            with self._session_factory() as session:
                token_rows = session.execute(select(ApiTokenRow).where(ApiTokenRow.username == username)).scalars()
                result = []
                for token_row in token_rows:
                    metadata = session.get(ApiTokenMetadataRow, token_row.token)
                    if metadata is None:
                        metadata = ApiTokenMetadataRow(
                            token=token_row.token,
                            token_id=str(uuid4()),
                            name="API token",
                            created_at=utc_now(),
                        )
                        session.add(metadata)
                    if metadata.managed:
                        result.append(
                            {
                                "id": metadata.token_id,
                                "name": metadata.name,
                                "createdAt": metadata.created_at,
                                "lastUsedAt": metadata.last_used_at,
                            }
                        )
                session.commit()
                return result
        return [
            metadata.copy()
            for token, metadata in self._metadata.items()
            if self._tokens[token].username == username and token in self._managed_tokens
        ]

    def get_metadata(self, token: str) -> dict[str, str | datetime | None] | None:
        if self._session_factory is not None:
            with self._session_factory() as session:
                metadata = session.get(ApiTokenMetadataRow, token)
                if metadata is None:
                    return None
                return {
                    "id": metadata.token_id,
                    "name": metadata.name,
                    "createdAt": metadata.created_at,
                    "lastUsedAt": metadata.last_used_at,
                }
        metadata = self._metadata.get(token)
        return metadata.copy() if metadata is not None else None

    def revoke_for_user(self, username: str, token_id: str) -> bool:
        if self._session_factory is not None:
            with self._session_factory() as session:
                metadata = session.execute(
                    select(ApiTokenMetadataRow)
                    .join(ApiTokenRow, ApiTokenRow.token == ApiTokenMetadataRow.token)
                    .where(ApiTokenMetadataRow.token_id == token_id, ApiTokenRow.username == username)
                ).scalar_one_or_none()
                if metadata is None:
                    return False
                token_row = session.get(ApiTokenRow, metadata.token)
                session.delete(metadata)
                if token_row is not None:
                    session.delete(token_row)
                session.commit()
                return True
        token = next(
            (
                token
                for token, metadata in self._metadata.items()
                if metadata["id"] == token_id and self._tokens[token].username == username
            ),
            None,
        )
        if token is None:
            return False
        del self._tokens[token]
        del self._metadata[token]
        self._managed_tokens.discard(token)
        return True

    def delete_for_user(self, username: str) -> int:
        if self._session_factory is not None:
            with self._session_factory() as session:
                rows = session.execute(select(ApiTokenRow).where(ApiTokenRow.username == username)).scalars().all()
                for row in rows:
                    metadata = session.get(ApiTokenMetadataRow, row.token)
                    if metadata is not None:
                        session.delete(metadata)
                    session.delete(row)
                session.commit()
                return len(rows)
        tokens = [token for token, user in self._tokens.items() if user.username == username]
        for token in tokens:
            self._tokens.pop(token, None)
            self._metadata.pop(token, None)
            self._managed_tokens.discard(token)
        return len(tokens)

    def get(self, token: str) -> UserIdentity | None:
        if self._session_factory is not None:
            with self._session_factory() as session:
                row = session.get(ApiTokenRow, token)
                if row is None:
                    return None
                return UserIdentity(
                    username=row.username,
                    avatar_url=row.avatar_url,
                    display_name=row.display_name,
                    groups=tuple(row.groups or ()),
                )
        return self._tokens.get(token)

    def list_identities(self) -> list[UserIdentity]:
        identities: dict[str, UserIdentity] = {}
        if self._session_factory is not None:
            with self._session_factory() as session:
                rows = session.execute(select(ApiTokenRow)).scalars().all()
                for row in rows:
                    identity = UserIdentity(
                        username=row.username,
                        avatar_url=row.avatar_url,
                        display_name=row.display_name,
                        groups=tuple(row.groups or ()),
                    )
                    existing = identities.get(identity.username)
                    if existing is None:
                        identities[identity.username] = identity
                        continue
                    identities[identity.username] = UserIdentity(
                        username=identity.username,
                        avatar_url=identity.avatar_url or existing.avatar_url,
                        display_name=identity.display_name or existing.display_name,
                        groups=tuple(dict.fromkeys((*existing.groups, *identity.groups))),
                    )
        else:
            for identity in self._tokens.values():
                existing = identities.get(identity.username)
                if existing is None:
                    identities[identity.username] = identity
                    continue
                identities[identity.username] = UserIdentity(
                    username=identity.username,
                    avatar_url=identity.avatar_url or existing.avatar_url,
                    display_name=identity.display_name or existing.display_name,
                    groups=tuple(dict.fromkeys((*existing.groups, *identity.groups))),
                )
        return sorted(identities.values(), key=lambda identity: identity.username.casefold())

    def merge_groups_for_user(self, username: str, groups: tuple[str, ...] | list[str]) -> int:
        resolved = tuple(dict.fromkeys(group.strip() for group in groups if group.strip()))
        if not resolved:
            return 0
        if self._session_factory is not None:
            with self._session_factory() as session:
                rows = session.execute(select(ApiTokenRow).where(ApiTokenRow.username == username)).scalars().all()
                count = len(rows)
                for row in rows:
                    row.groups = list(dict.fromkeys((*tuple(row.groups or ()), *resolved)))
                session.commit()
                return count
        count = 0
        for token, identity in list(self._tokens.items()):
            if identity.username != username:
                continue
            self._tokens[token] = UserIdentity(
                username=identity.username,
                avatar_url=identity.avatar_url,
                display_name=identity.display_name,
                groups=tuple(dict.fromkeys((*identity.groups, *resolved))),
            )
            count += 1
        return count

    def get_by_username(self, username: str) -> UserIdentity | None:
        if self._session_factory is not None:
            with self._session_factory() as session:
                stmt = (
                    select(ApiTokenRow)
                    .where(ApiTokenRow.username == username, ApiTokenRow.display_name.is_not(None))
                    .limit(1)
                )
                row = session.execute(stmt).scalar_one_or_none()
                if row is None:
                    stmt = select(ApiTokenRow).where(ApiTokenRow.username == username).limit(1)
                    row = session.execute(stmt).scalar_one_or_none()
                if row is None:
                    return None
                return UserIdentity(
                    username=row.username,
                    avatar_url=row.avatar_url,
                    display_name=row.display_name,
                    groups=tuple(row.groups or ()),
                )
        matching_users = [user for user in self._tokens.values() if user.username == username]
        return next((user for user in matching_users if user.display_name is not None), None) or next(
            iter(matching_users), None
        )
