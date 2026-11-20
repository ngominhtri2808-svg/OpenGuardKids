from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

class EnrollmentCreate(BaseModel):
    device_name: str = Field(min_length=1, max_length=100)

class EnrollmentCode(BaseModel):
    code: str
    expires_at: datetime

class DeviceEnroll(BaseModel):
    code: str = Field(min_length=8, max_length=8)
    device_fingerprint: str = Field(min_length=16, max_length=255)
    device_name: str = Field(min_length=1, max_length=100)
    os_version: str | None = Field(default=None, max_length=100)

class DeviceTokenPair(BaseModel):
    device_id: str
    child_id: str
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    access_expires_in: int = 900

class TokenRefresh(BaseModel):
    refresh_token: str

class HeartbeatIn(BaseModel):
    policy_version: int = Field(ge=0)
    quota_used_sec: int = Field(ge=0)
    is_locked: bool = False

class CommandResult(BaseModel):
    status: str
    error_message: str | None = Field(default=None, max_length=500)

class DeviceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    child_id: str
    name: str
    os_version: str | None
    is_active: bool
    last_seen_at: datetime | None
    policy_version: int
