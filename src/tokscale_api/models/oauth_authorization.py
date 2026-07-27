from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class OAuthAuthorization:
    state: str
    code_verifier: str
    expires_at: datetime
    device_code: str | None = None
