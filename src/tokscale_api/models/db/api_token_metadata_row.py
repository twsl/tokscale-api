from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from tokscale_api.models.db.base import Base


class ApiTokenMetadataRow(Base):
    __tablename__ = "api_token_metadata"

    token: Mapped[str] = mapped_column(ForeignKey("api_tokens.token", ondelete="CASCADE"), primary_key=True)
    token_id: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    managed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
