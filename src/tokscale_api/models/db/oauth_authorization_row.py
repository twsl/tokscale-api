from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from tokscale_api.models.db.base import Base


class OAuthAuthorizationRow(Base):
    __tablename__ = "oauth_authorizations"

    state: Mapped[str] = mapped_column(String, primary_key=True)
    device_code: Mapped[str | None] = mapped_column(String, nullable=True)
    code_verifier: Mapped[str] = mapped_column(String, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
