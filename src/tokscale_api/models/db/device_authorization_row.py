from datetime import datetime

from sqlalchemy import JSON, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from tokscale_api.models.db.base import Base


class DeviceAuthorizationRow(Base):
    __tablename__ = "device_authorizations"

    device_code: Mapped[str] = mapped_column(String, primary_key=True)
    user_code: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    device_name: Mapped[str] = mapped_column(String, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    interval: Mapped[int] = mapped_column(Integer, nullable=False)
    username: Mapped[str | None] = mapped_column(String, nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String, nullable=True)
    display_name: Mapped[str | None] = mapped_column(String, nullable=True)
    groups: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    token: Mapped[str | None] = mapped_column(String, nullable=True)
