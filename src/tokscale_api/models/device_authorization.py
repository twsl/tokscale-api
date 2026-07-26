from dataclasses import dataclass
from datetime import datetime

from tokscale_api.models.user_identity import UserIdentity


@dataclass
class DeviceAuthorization:
    device_code: str
    user_code: str
    device_name: str
    expires_at: datetime
    interval: int
    user: UserIdentity | None = None
    token: str | None = None
