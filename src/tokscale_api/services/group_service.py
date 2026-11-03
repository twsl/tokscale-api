from dataclasses import dataclass, field
from secrets import token_urlsafe
from typing import Any, cast
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.engine import CursorResult

from tokscale_api.core.database import SessionFactory
from tokscale_api.models.db import GroupInviteRow, GroupMemberRow, GroupRow
from tokscale_api.models.user_identity import UserIdentity


@dataclass
class Group:
    id: str
    name: str
    slug: str
    description: str | None
    is_public: bool
    owner: UserIdentity
    members: dict[str, tuple[UserIdentity, str]] = field(default_factory=dict)
    invites: dict[str, str] = field(default_factory=dict)


class GroupService:
    def __init__(self, session_factory: SessionFactory | None = None) -> None:
        self._session_factory = session_factory
        self._groups: dict[str, Group] = {}

    def list_groups(self, user: UserIdentity | None = None) -> list[Group]:
        if self._session_factory is not None:
            with self._session_factory() as session:
                rows = session.execute(select(GroupRow).order_by(GroupRow.name)).scalars().all()
                return [
                    self._load_group(session, row)
                    for row in rows
                    if row.is_public or self._is_member(session, row.id, user)
                ]
        return [
            group
            for group in self._groups.values()
            if group.is_public or (user is not None and user.username in group.members)
        ]

    def create(self, name: str, description: str | None, is_public: bool, owner: UserIdentity) -> Group:
        if self._session_factory is not None:
            with self._session_factory() as session:
                slug_base = "-".join(name.lower().split()) or "group"
                slug = slug_base
                suffix = 2
                while session.execute(select(GroupRow).where(GroupRow.slug == slug)).scalar_one_or_none() is not None:
                    slug = f"{slug_base}-{suffix}"
                    suffix += 1
                row = GroupRow(
                    id=str(uuid4()),
                    name=name,
                    slug=slug,
                    description=description,
                    is_public=is_public,
                    owner_username=owner.username,
                    owner_avatar_url=owner.avatar_url,
                )
                session.add(row)
                session.add(
                    GroupMemberRow(group_id=row.id, username=owner.username, avatar_url=owner.avatar_url, role="owner")
                )
                session.commit()
                return self._load_group(session, row)
        slug_base = "-".join(name.lower().split()) or "group"
        slug = slug_base
        suffix = 2
        while slug in self._groups:
            slug = f"{slug_base}-{suffix}"
            suffix += 1
        group = Group(str(uuid4()), name, slug, description, is_public, owner)
        group.members[owner.username] = (owner, "owner")
        self._groups[slug] = group
        return group

    def get(self, slug: str) -> Group | None:
        if self._session_factory is not None:
            with self._session_factory() as session:
                row = session.execute(select(GroupRow).where(GroupRow.slug == slug)).scalar_one_or_none()
                return self._load_group(session, row) if row is not None else None
        return self._groups.get(slug)

    def update(self, group: Group, name: str, description: str | None, is_public: bool) -> Group | None:
        if self._session_factory is not None:
            with self._session_factory() as session:
                row = session.get(GroupRow, group.id)
                if row is None:
                    return None
                if name != row.name:
                    slug_base = "-".join(name.lower().split()) or "group"
                    slug = slug_base
                    suffix = 2
                    while (
                        session.execute(
                            select(GroupRow).where(GroupRow.slug == slug, GroupRow.id != row.id)
                        ).scalar_one_or_none()
                        is not None
                    ):
                        slug = f"{slug_base}-{suffix}"
                        suffix += 1
                    row.slug = slug
                row.name = name
                row.description = description
                row.is_public = is_public
                session.commit()
                return self._load_group(session, row)
        old_slug = group.slug
        slug_base = "-".join(name.lower().split()) or "group"
        slug = slug_base
        suffix = 2
        while slug in self._groups and slug != old_slug:
            slug = f"{slug_base}-{suffix}"
            suffix += 1
        self._groups.pop(old_slug, None)
        group.name = name
        group.slug = slug
        group.description = description
        group.is_public = is_public
        self._groups[slug] = group
        return group

    def delete(self, group: Group) -> bool:
        if self._session_factory is not None:
            with self._session_factory() as session:
                row = session.get(GroupRow, group.id)
                if row is None:
                    return False
                session.execute(delete(GroupInviteRow).where(GroupInviteRow.group_id == group.id))
                session.execute(delete(GroupMemberRow).where(GroupMemberRow.group_id == group.id))
                session.delete(row)
                session.commit()
                return True
        return self._groups.pop(group.slug, None) is not None

    def member(self, group: Group, username: str) -> tuple[UserIdentity, str] | None:
        return group.members.get(username)

    def join(self, group: Group, user: UserIdentity) -> None:
        if self._session_factory is not None:
            with self._session_factory() as session:
                session.merge(
                    GroupMemberRow(group_id=group.id, username=user.username, avatar_url=user.avatar_url, role="member")
                )
                session.commit()
            return
        group.members[user.username] = (user, "member")

    def leave(self, group: Group, user: UserIdentity) -> bool:
        if user.username == group.owner.username:
            return False
        if self._session_factory is not None:
            with self._session_factory() as session:
                result = session.execute(
                    delete(GroupMemberRow).where(
                        GroupMemberRow.group_id == group.id,
                        GroupMemberRow.username == user.username,
                    )
                )
                session.commit()
                return cast(CursorResult[Any], result).rowcount > 0
        return group.members.pop(user.username, None) is not None

    def invite(self, group: Group, user: UserIdentity) -> str:
        token = token_urlsafe(18)
        if self._session_factory is not None:
            with self._session_factory() as session:
                session.add(GroupInviteRow(token=token, group_id=group.id, invited_username=user.username))
                session.commit()
            return token
        group.invites[token] = user.username
        return token

    def join_invite(self, token: str, user: UserIdentity) -> Group | None:
        if self._session_factory is not None:
            with self._session_factory() as session:
                invite = session.execute(
                    select(GroupInviteRow).where(GroupInviteRow.token == token)
                ).scalar_one_or_none()
                if invite is None:
                    return None
                group_row = session.get(GroupRow, invite.group_id)
                if group_row is None:
                    return None
                session.delete(invite)
                session.merge(
                    GroupMemberRow(
                        group_id=group_row.id, username=user.username, avatar_url=user.avatar_url, role="member"
                    )
                )
                session.commit()
                return self._load_group(session, group_row)
        for group in self._groups.values():
            if token in group.invites:
                group.invites.pop(token)
                self.join(group, user)
                return group
        return None

    def set_role(self, group: Group, username: str, role: str) -> bool:
        if self._session_factory is not None:
            if role not in {"member", "admin", "owner"}:
                return False
            with self._session_factory() as session:
                member = session.execute(
                    select(GroupMemberRow).where(
                        GroupMemberRow.group_id == group.id,
                        GroupMemberRow.username == username,
                    )
                ).scalar_one_or_none()
                if member is None:
                    return False
                member.role = role
                if role == "owner":
                    row = session.get(GroupRow, group.id)
                    if row is not None:
                        row.owner_username = member.username
                        row.owner_avatar_url = member.avatar_url
                session.commit()
                return True
        member = group.members.get(username)
        if member is None or role not in {"member", "admin", "owner"}:
            return False
        group.members[username] = (member[0], role)
        if role == "owner":
            group.owner = member[0]
        return True

    @staticmethod
    def _is_member(session, group_id: str, user: UserIdentity | None) -> bool:
        if user is None:
            return False
        return (
            session.execute(
                select(GroupMemberRow).where(
                    GroupMemberRow.group_id == group_id,
                    GroupMemberRow.username == user.username,
                )
            ).scalar_one_or_none()
            is not None
        )

    @staticmethod
    def _load_group(session, row: GroupRow) -> Group:
        members = session.execute(select(GroupMemberRow).where(GroupMemberRow.group_id == row.id)).scalars().all()
        invites = session.execute(select(GroupInviteRow).where(GroupInviteRow.group_id == row.id)).scalars().all()
        return Group(
            id=row.id,
            name=row.name,
            slug=row.slug,
            description=row.description,
            is_public=row.is_public,
            owner=UserIdentity(row.owner_username, row.owner_avatar_url),
            members={
                member.username: (UserIdentity(member.username, member.avatar_url), member.role) for member in members
            },
            invites={invite.token: invite.invited_username for invite in invites},
        )


def group_json(group: Group) -> dict[str, object]:
    return {
        "id": group.id,
        "name": group.name,
        "slug": group.slug,
        "description": group.description,
        "avatarUrl": None,
        "isPublic": group.is_public,
        "timeZone": "UTC",
        "weekStartsOn": 1,
        "createdBy": group.owner.username,
        "createdAt": None,
        "updatedAt": None,
        "owner": {"username": group.owner.username, "avatarUrl": group.owner.avatar_url},
        "memberCount": len(group.members),
    }
