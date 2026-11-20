
import uuid

from sqlalchemy import (
    Column,
    String,
    DateTime,
    ForeignKey,
)

from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base
from app.core.encrypted import EncryptedJSON


class AuditLog(Base):
    __tablename__ = "audit_logs"

    # Khóa chính của nhật ký
    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    # Người thực hiện thao tác
    actor_user_id = Column(
        String(36),
        ForeignKey("users.id"),
        nullable=True,
        index=True,
    )

    # Hồ sơ trẻ liên quan đến thao tác
    child_id = Column(
        String(36),
        ForeignKey("children.id"),
        nullable=True,
        index=True,
    )

    # Tên hành động được thực hiện
    action = Column(
        String(100),
        nullable=False,
        index=True,
    )

    # Dữ liệu trước khi thay đổi
    old_values = Column(
        EncryptedJSON(),
        nullable=True,
    )

    # Dữ liệu sau khi thay đổi
    new_values = Column(
        EncryptedJSON(),
        nullable=True,
    )

    # Địa chỉ IP của người thực hiện
    ip_address = Column(
        String(45),
        nullable=True,
    )

    # Thời điểm ghi nhật ký
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )

    # Quan hệ với tài khoản người thực hiện
    actor = relationship(
        "User",
        back_populates="audit_logs",
        foreign_keys=[actor_user_id],
    )

    # Quan hệ với hồ sơ trẻ
    child = relationship(
        "Child",
        back_populates="audit_logs",
    )
