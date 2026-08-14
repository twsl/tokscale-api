from sqlalchemy import Boolean, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from tokscale_api.models.db.base import Base


class GroupRow(Base):
    __tablename__ = "groups"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    owner_username: Mapped[str] = mapped_column(String, nullable=False)
    owner_avatar_url: Mapped[str | None] = mapped_column(String, nullable=True)
