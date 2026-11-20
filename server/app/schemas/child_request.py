from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

class ChildRequestCreate(BaseModel):
    requested_minutes: int = Field(default=15, ge=1, le=120)

class ChildRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    child_id: str
    device_id: str
    requested_minutes: int
    status: str
    reviewed_by: str | None
    reviewed_at: datetime | None
    created_at: datetime

class ChildRequestReview(BaseModel):
    status: str
