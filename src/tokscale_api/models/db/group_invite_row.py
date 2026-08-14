from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from tokscale_api.models.db.base import Base


class GroupInviteRow(Base):
    __tablename__ = "group_invites"

    token: Mapped[str] = mapped_column(String, primary_key=True)
    group_id: Mapped[str] = mapped_column(ForeignKey("groups.id", ondelete="CASCADE"), nullable=False, index=True)
    invited_username: Mapped[str] = mapped_column(String, nullable=False)
