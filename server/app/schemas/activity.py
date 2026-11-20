from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

EventType = Literal["app_start", "app_stop", "domain_query", "blocked_app", "blocked_domain", "quota_warning", "locked", "unlock_request", "override_granted"]

class ActivityIngest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: str = Field(min_length=1, max_length=36)
    ts: datetime
    child_id: str
    type: EventType
    subject: str | None = Field(default=None, max_length=255)
    duration_sec: int | None = Field(default=None, ge=0)
    policy_id: str | None = None

class ActivityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    event_id: str
    ts: datetime
    device_id: str
    child_id: str
    type: EventType
    subject: str | None
    duration_sec: int | None
    policy_id: str | None
