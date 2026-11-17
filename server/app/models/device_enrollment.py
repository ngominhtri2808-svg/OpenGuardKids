
import uuid

from sqlalchemy import (
    Column,
    String,
    DateTime,
    ForeignKey,
    CheckConstraint,
    UniqueConstraint,
)

from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class DeviceEnrollment(Base):
    __tablename__ = "device_enrollments"

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'used', 'expired', 'revoked')",
            name="ck_enrollment_status",
        ),
        UniqueConstraint(
            "pairing_code_hash",
            name="uq_enrollment_pairing_code_hash",
        ),
    )

    # ID của lần đăng ký thiết bị
    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    # Phụ huynh tạo mã ghép đôi
    parent_id = Column(
        String(36),
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    # Hồ sơ trẻ mà thiết bị sẽ được liên kết
    child_id = Column(
        String(36),
        ForeignKey("children.id"),
        nullable=False,
        index=True,
    )

    # Dấu vân tay của thiết bị
    device_fingerprint = Column(
        String(255),
        nullable=True,
    )

    # Chỉ lưu mã ghép đôi đã băm, không lưu mã gốc
    pairing_code_hash = Column(
        String(255),
        nullable=False,
    )

    # pending, used, expired, revoked
    status = Column(
        String(20),
        nullable=False,
        default="pending",
    )

    # Thời điểm mã ghép đôi hết hạn
    expires_at = Column(
        DateTime(timezone=True),
        nullable=False,
    )

    # Thời điểm mã được sử dụng thành công
    used_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Thời điểm tạo mã
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Quan hệ với User
    parent = relationship(
        "User",
        back_populates="device_enrollments",
        foreign_keys=[parent_id],
    )

    # Quan hệ với Child
    child = relationship(
        "Child",
        back_populates="device_enrollments",
    )
