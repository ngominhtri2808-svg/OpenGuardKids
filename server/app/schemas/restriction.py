from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


RestrictionType = Literal["app", "domain"]
RestrictionAction = Literal["allow", "block"]


class RestrictionCreate(BaseModel):
    # Từ chối các trường không được khai báo ở đây
    model_config = ConfigDict(extra="forbid")

    # Quy tắc áp dụng cho ứng dụng hay tên miền
    type: RestrictionType

    # Tên ứng dụng hoặc tên miền, tối đa 255 ký tự
    value: str = Field(min_length=1, max_length=255)

    # Cho phép đối tượng hay chặn đối tượng đó
    action: RestrictionAction


class RestrictionRead(BaseModel):
    # Cho phép Pydantic đọc trực tiếp từ SQLAlchemy object
    model_config = ConfigDict(from_attributes=True)

    id: str
    policy_id: str
    type: RestrictionType
    value: str
    action: RestrictionAction
    created_at: datetime
    updated_at: datetime