
import uuid

from sqlalchemy import (
    Column,
    String,
    Integer,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
)

from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class Activity(Base):
    __tablename__ = "activities"

    __table_args__ = (
        # Chỉ chấp nhận các loại sự kiện trong tài liệu Word
        CheckConstraint(
            "type IN ("
            "'app_start', "
            "'app_stop', "
            "'domain_query', "
            "'blocked_app', "
            "'blocked_domain', "
            "'quota_warning', "
            "'locked', "
            "'unlock_request', "
            "'override_granted'"
            ")",
            name="ck_activity_type",
        ),

        # Thời lượng không được âm
        CheckConstraint(
            "duration_sec IS NULL OR duration_sec >= 0",
            name="ck_activity_duration",
        ),

        # Một thiết bị không được gửi trùng một event_id
        UniqueConstraint(
            "device_id",
            "event_id",
            name="uq_activity_device_event",
        ),
    )

    # ID nội bộ của bản ghi trong Database
    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    # ID do Agent tạo, dùng chống ghi nhận sự kiện trùng
    event_id = Column(
        String(36),
        nullable=False,
    )

    # Thời điểm sự kiện thực tế xảy ra
    ts = Column(
    DateTime(timezone=True),
    nullable=False,
    )

    # Thiết bị phát sinh sự kiện
    device_id = Column(
        String(36),
        ForeignKey("devices.id"),
        nullable=False,
        index=True,
    )

    # Trẻ liên quan đến sự kiện
    child_id = Column(
        String(36),
        ForeignKey("children.id"),
        nullable=False,
        index=True,
    )

    # Loại sự kiện
    type = Column(
        String(30),
        nullable=False,
    )

    # Tên ứng dụng hoặc tên miền cấp hai
    subject = Column(
        String(255),
        nullable=True,
    )

    # Thời lượng hoạt động tính bằng giây
    duration_sec = Column(
        Integer,
        nullable=True,
    )

    # Phiên bản chính sách liên quan đến sự kiện
    policy_id = Column(
        String(36),
        ForeignKey("policies.id"),
        nullable=True,
        index=True,
    )

    # Quan hệ với thiết bị
    device = relationship(
        "Device",
        back_populates="activities",
    )

    # Quan hệ với hồ sơ trẻ
    child = relationship(
        "Child",
        back_populates="activities",
    )

    # Quan hệ với chính sách
    policy = relationship(
        "Policy",
        back_populates="activities",
    )
