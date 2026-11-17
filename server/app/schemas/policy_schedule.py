from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.policy import PolicyRead


class PolicyScheduleCreate(BaseModel):
    # Từ chối các trường không khai báo trong schema
    model_config = ConfigDict(extra="forbid")

    # Theo giờ địa phương của trẻ: 0 = Thứ Hai, 6 = Chủ nhật
    day_of_week: int = Field(ge=0, le=6)

    # Theo giờ địa phương của trẻ: 0 đến 47, mỗi slot tương ứng 30 phút
    slot_index: int = Field(ge=0, le=47)

    # Khung giờ này được dùng máy hay không
    is_allowed: bool


class PolicyScheduleRead(BaseModel):
    # Cho phép đọc trực tiếp từ đối tượng SQLAlchemy
    model_config = ConfigDict(from_attributes=True)

    id: str
    policy_id: str
    day_of_week: int
    slot_index: int
    is_allowed: bool


class PolicyScheduleReplace(BaseModel):
    """Thay toàn bộ các slot được khai báo cho một phiên bản Policy."""

    model_config = ConfigDict(extra="forbid")

    schedules: list[PolicyScheduleCreate] = Field(max_length=336)

    @field_validator("schedules")
    @classmethod
    def reject_duplicate_slots(
        cls,
        schedules: list[PolicyScheduleCreate],
    ) -> list[PolicyScheduleCreate]:
        positions = [(item.day_of_week, item.slot_index) for item in schedules]
        if len(positions) != len(set(positions)):
            raise ValueError("Không được lặp ngày và khung giờ trong cùng một lịch")
        return schedules


class EffectivePolicyScheduleRead(BaseModel):
    child_id: str
    timezone_name: str
    evaluated_at_utc: datetime
    local_day_of_week: int
    local_slot_index: int
    policy: PolicyRead
    schedule: PolicyScheduleRead | None
