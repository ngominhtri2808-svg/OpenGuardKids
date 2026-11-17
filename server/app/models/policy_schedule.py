
import uuid

from sqlalchemy import (
    Column,
    String,
    Integer,
    Boolean,
    ForeignKey,
    CheckConstraint,
    UniqueConstraint,
)

from sqlalchemy.orm import relationship

from app.core.database import Base


class PolicySchedule(Base):
    __tablename__ = "policy_schedules"

    __table_args__ = (
        # Thứ trong tuần chỉ từ 0 đến 6
        CheckConstraint(
            "day_of_week >= 0 AND day_of_week <= 6",
            name="ck_schedule_day_of_week",
        ),

        # Khung giờ chỉ từ 0 đến 47
        CheckConstraint(
            "slot_index >= 0 AND slot_index <= 47",
            name="ck_schedule_slot_index",
        ),

        # Mỗi chính sách chỉ có một bản ghi cho
        # mỗi ngày và mỗi khung giờ
        UniqueConstraint(
            "policy_id",
            "day_of_week",
            "slot_index",
            name="uq_policy_schedule_slot",
        ),
    )

    # Khóa chính
    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    # Chính sách sở hữu khung giờ này
    policy_id = Column(
        String(36),
        ForeignKey("policies.id"),
        nullable=False,
        index=True,
    )

    # Ngày trong tuần theo múi giờ của Child: 0 = Thứ 2, 6 = Chủ nhật
    day_of_week = Column(
        Integer,
        nullable=False,
    )

    # Khung giờ: 0 đến 47
    slot_index = Column(
        Integer,
        nullable=False,
    )

    # Có được phép sử dụng máy tính không?
    is_allowed = Column(
        Boolean,
        nullable=False,
    )

    # Quan hệ với Policy
    policy = relationship(
        "Policy",
        back_populates="schedules",
    )
