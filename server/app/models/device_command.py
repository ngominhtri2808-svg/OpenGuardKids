
import uuid

from sqlalchemy import (
    Column,
    String,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
    JSON,
)

from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class DeviceCommand(Base):
    __tablename__ = "device_commands"

    __table_args__ = (
        # Chỉ chấp nhận các loại lệnh hợp lệ
        CheckConstraint(
            "command_type IN ('lock', 'unlock', 'add_time')",
            name="ck_device_command_type",
        ),

        # Chỉ chấp nhận các trạng thái hợp lệ
        CheckConstraint(
            "status IN ('pending', 'delivered', 'executed', 'failed', 'expired')",
            name="ck_device_command_status",
        ),

        # Một thiết bị không được có hai lệnh
        # cùng một idempotency key
        UniqueConstraint(
            "device_id",
            "idempotency_key",
            name="uq_device_command_idempotency",
        ),
    )

    # ID của lệnh
    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    # Thiết bị nhận lệnh
    device_id = Column(
        String(36),
        ForeignKey("devices.id"),
        nullable=False,
        index=True,
    )

    # Loại lệnh: lock, unlock, add_time
    command_type = Column(
        String(30),
        nullable=False,
    )

    # Dữ liệu bổ sung của lệnh
    payload = Column(
        JSON,
        nullable=True,
    )

    # Trạng thái thực hiện lệnh
    status = Column(
        String(20),
        nullable=False,
        default="pending",
        index=True,
    )

    # Khóa chống thực thi lệnh trùng lặp
    idempotency_key = Column(
        String(100),
        nullable=False,
    )

    # Thời điểm tạo lệnh
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )

    # Thời điểm Agent nhận lệnh
    delivered_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Thời điểm Agent thực thi xong
    executed_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Thời điểm lệnh hết hạn
    expires_at = Column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    # Thông tin lỗi nếu thực thi thất bại
    error_message = Column(
        String(500),
        nullable=True,
    )

    # Quan hệ với thiết bị nhận lệnh
    device = relationship(
        "Device",
        back_populates="commands",
    )
