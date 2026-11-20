from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator


class PolicyCreate(BaseModel):
    # Từ chối các trường ngoài danh sách bên dưới
    model_config = ConfigDict(extra="forbid")

    # Hạn mức mỗi ngày từ thứ Hai đến thứ Sáu
    weekday_limit_minutes: int = Field(default=120, ge=0)

    # Hạn mức mỗi ngày vào thứ Bảy và Chủ nhật
    weekend_limit_minutes: int = Field(default=120, ge=0)

    # Thời điểm bắt đầu áp dụng; có thể để trống
    effective_from: datetime | None = None

    @field_validator("effective_from")
    @classmethod
    def require_timezone_offset(
        cls,
        value: datetime | None,
    ) -> datetime | None:
        if value is None:
            return value

        if value.utcoffset() is None:
            raise ValueError(
                "effective_from phải kèm offset múi giờ, ví dụ "
                "2026-11-17T18:00:00-05:00"
            )

        return value.astimezone(timezone.utc)


class PolicyRead(BaseModel):
    # Cho phép Pydantic đọc dữ liệu trực tiếp từ SQLAlchemy object
    model_config = ConfigDict(from_attributes=True)

    id: str
    child_id: str
    version: int
    signature: str | None
    weekday_limit_minutes: int
    weekend_limit_minutes: int
    is_active: bool
    effective_from: datetime | None
    created_at: datetime
    updated_at: datetime

    @field_serializer(
        "effective_from",
        "created_at",
        "updated_at",
        when_used="json",
    )
    def serialize_utc(self, value: datetime | None) -> datetime | None:
        if value is None:
            return None

        # SQLite trả DateTime không kèm tzinfo. Các DateTime do ứng dụng lưu
        # được chuẩn hóa UTC, vì vậy gắn UTC rồi trả về UTC rõ ràng.
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)
