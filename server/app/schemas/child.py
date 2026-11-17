from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator


DEFAULT_TIMEZONE = "Asia/Ho_Chi_Minh"


def _validate_timezone_name(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(
            "timezone_name phải là tên múi giờ IANA hợp lệ, "
            "ví dụ Asia/Ho_Chi_Minh hoặc America/New_York"
        ) from exc
    return value


class ChildCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    date_of_birth: date | None = None
    timezone_name: str = DEFAULT_TIMEZONE

    @field_validator("timezone_name")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        return _validate_timezone_name(value)


class ChildTimezoneUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    timezone_name: str

    @field_validator("timezone_name")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        return _validate_timezone_name(value)


class ChildRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    date_of_birth: date | None
    timezone_name: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @field_serializer("created_at", "updated_at", when_used="json")
    def serialize_utc(self, value: datetime) -> datetime:
        # SQLite trả DateTime naive; trong ứng dụng các timestamp này được
        # lưu theo UTC nên khi trả API gắn lại UTC rõ ràng.
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
