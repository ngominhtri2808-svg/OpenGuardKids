
import uuid

from sqlalchemy import (
    Column,
    String,
    Boolean,
    Date,
    DateTime,
    ForeignKey
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base
from app.core.encrypted import EncryptedString, EncryptedDate


class Child(Base):
    __tablename__ = "children"

    # Khóa chính của hồ sơ trẻ
    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    # Phụ huynh quản lý trẻ
    parent_id = Column(
        String(36),
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    # Tài khoản đăng nhập riêng của trẻ (nếu có)
    user_id = Column(
        String(36),
        ForeignKey("users.id"),
        unique=True,
        nullable=True
    )

    # Tên trẻ
    name = Column(
        EncryptedString(),
        nullable=False
    )

    # Múi giờ IANA dùng để diễn giải lịch Policy của trẻ
    timezone_name = Column(
        String(64),
        nullable=False,
        default="Asia/Ho_Chi_Minh",
        server_default="Asia/Ho_Chi_Minh",
    )

    # Ngày sinh của trẻ
    date_of_birth = Column(
        EncryptedDate(),
        nullable=True
    )

    # Trạng thái hồ sơ
    is_active = Column(
        Boolean,
        nullable=False,
        default=True
    )

    # Thời gian tạo hồ sơ
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # Thời gian cập nhật hồ sơ
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    # Quan hệ với tài khoản phụ huynh
    parent = relationship(
        "User",
        foreign_keys=[parent_id],
        back_populates="children"
    )

    # Quan hệ với tài khoản riêng của trẻ
    user = relationship(
        "User",
        foreign_keys=[user_id],
        back_populates="child_profile"
    )
    # Danh sách thiết bị của trẻ
    devices = relationship(
        "Device",
        back_populates="child"
    )
    # Danh sách các phiên bản chính sách của trẻ
    policies = relationship(
        "Policy",
        back_populates="child"
    )    
    # Danh sách sự kiện của trẻ
    activities = relationship(
        "Activity",
        back_populates="child"
    )
    device_enrollments = relationship(
        "DeviceEnrollment",
        back_populates="child",
    )
    # Danh sách yêu cầu xin thêm giờ của trẻ
    requests = relationship(
        "ChildRequest",
        back_populates="child",
    )
    # Danh sách nhật ký liên quan đến hồ sơ trẻ
    audit_logs = relationship(
        "AuditLog",
        back_populates="child",
    )
