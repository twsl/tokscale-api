from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from tokscale_api.models.db.base import Base


class GroupMemberRow(Base):
    __tablename__ = "group_members"

    group_id: Mapped[str] = mapped_column(ForeignKey("groups.id", ondelete="CASCADE"), primary_key=True)
    username: Mapped[str] = mapped_column(String, primary_key=True)
    avatar_url: Mapped[str | None] = mapped_column(String, nullable=True)
    role: Mapped[str] = mapped_column(String, nullable=False, default="member")
