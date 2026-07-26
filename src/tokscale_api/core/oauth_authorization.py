from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class OAuthAuthorization:
    state: str
    device_code: str
    code_verifier: str
    expires_at: datetime
