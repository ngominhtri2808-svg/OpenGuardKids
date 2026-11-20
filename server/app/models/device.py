
import uuid

from sqlalchemy import (
    Column,
    String,
    Boolean,
    Integer,
    DateTime,
    ForeignKey
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base
from app.core.encrypted import EncryptedString


class Device(Base):
    __tablename__ = "devices"

    # Khóa chính của thiết bị
    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    # Thiết bị thuộc về hồ sơ trẻ nào
    child_id = Column(
        String(36),
        ForeignKey("children.id"),
        nullable=False,
        index=True
    )

    # Tên thiết bị
    name = Column(
        EncryptedString(),
        nullable=False
    )

    # Dấu vân tay nhận diện thiết bị
    device_fingerprint = Column(
        String(255),
        unique=True,
        nullable=False
    )

    # Phiên bản hệ điều hành
    os_version = Column(
        String(100),
        nullable=True
    )

    # Trạng thái thiết bị
    is_active = Column(
        Boolean,
        nullable=False,
        default=True
    )

    # Thời điểm thiết bị liên lạc Server gần nhất
    last_seen_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    # Phiên bản chính sách đang áp dụng
    policy_version = Column(
        Integer,
        nullable=False,
        default=0
    )

    # Thời điểm tạo thiết bị
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # Thời điểm cập nhật thiết bị
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    # Quan hệ với hồ sơ trẻ
    child = relationship(
        "Child",
        back_populates="devices"
    )
    # Danh sách sự kiện phát sinh từ thiết bị
    activities = relationship(
        "Activity",
        back_populates="device"
    )
    # Danh sách token xác thực của thiết bị
    tokens = relationship(
        "DeviceToken",
        back_populates="device",
    )
    # Danh sách yêu cầu được gửi từ thiết bị
    requests = relationship(
        "ChildRequest",
        back_populates="device",
    )    
    # Danh sách lệnh Server gửi đến thiết bị
    commands = relationship(
        "DeviceCommand",
        back_populates="device",
    )
