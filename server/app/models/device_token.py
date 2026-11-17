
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


class DeviceToken(Base):
    __tablename__ = "device_tokens"

    __table_args__ = (
        CheckConstraint(
            "token_type IN ('access', 'refresh')",
            name="ck_device_token_type",
        ),
        UniqueConstraint(
            "token_hash",
            name="uq_device_token_hash",
        ),
    )

    # ID của bản ghi token
    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    # Token thuộc về thiết bị nào
    device_id = Column(
        String(36),
        ForeignKey("devices.id"),
        nullable=False,
        index=True,
    )

    # Chỉ lưu hash, không lưu token gốc
    token_hash = Column(
        String(255),
        nullable=False,
    )

    # Loại token: access hoặc refresh
    token_type = Column(
        String(20),
        nullable=False,
    )

    # Thời điểm token hết hạn
    expires_at = Column(
        DateTime(timezone=True),
        nullable=False,
    )

    # Thời điểm token bị thu hồi
    revoked_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Thời điểm token được sử dụng gần nhất
    last_used_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Thời điểm tạo token
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Quan hệ với thiết bị
    device = relationship(
        "Device",
        back_populates="tokens",
    )
