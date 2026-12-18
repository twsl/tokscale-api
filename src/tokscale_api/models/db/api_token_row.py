from sqlalchemy import JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from tokscale_api.models.db.base import Base


class ApiTokenRow(Base):
    __tablename__ = "api_tokens"

    token: Mapped[str] = mapped_column(String, primary_key=True)
    username: Mapped[str] = mapped_column(String, nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(String, nullable=True)
    display_name: Mapped[str | None] = mapped_column(String, nullable=True)
    groups: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
