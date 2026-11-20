from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict

class AuditRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    actor_user_id: str | None
    child_id: str | None
    action: str
    old_values: dict[str, Any] | None
    new_values: dict[str, Any] | None
    ip_address: str | None
    created_at: datetime
