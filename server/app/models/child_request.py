
import uuid

from sqlalchemy import (
    Column,
    String,
    Integer,
    DateTime,
    ForeignKey,
    CheckConstraint,
)

from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class ChildRequest(Base):
    __tablename__ = "child_requests"

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="ck_child_request_status",
        ),
        CheckConstraint(
            "requested_minutes > 0",
            name="ck_child_request_minutes",
        ),
    )

    # ID của yêu cầu
    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    # Hồ sơ trẻ gửi yêu cầu
    child_id = Column(
        String(36),
        ForeignKey("children.id"),
        nullable=False,
        index=True,
    )

    # Thiết bị gửi yêu cầu
    device_id = Column(
        String(36),
        ForeignKey("devices.id"),
        nullable=False,
        index=True,
    )

    # Số phút trẻ muốn xin thêm
    requested_minutes = Column(
        Integer,
        nullable=False,
    )

    # Trạng thái: pending, approved, rejected
    status = Column(
        String(20),
        nullable=False,
        default="pending",
        index=True,
    )

    # Tài khoản phụ huynh xử lý yêu cầu
    reviewed_by = Column(
        String(36),
        ForeignKey("users.id"),
        nullable=True,
    )

    # Thời điểm phụ huynh xử lý
    reviewed_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Thời điểm trẻ gửi yêu cầu
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Quan hệ với hồ sơ trẻ
    child = relationship(
        "Child",
        back_populates="requests",
    )

    # Quan hệ với thiết bị
    device = relationship(
        "Device",
        back_populates="requests",
    )

    # Quan hệ với phụ huynh xử lý
    reviewer = relationship(
        "User",
        back_populates="reviewed_child_requests",
        foreign_keys=[reviewed_by],
    )
