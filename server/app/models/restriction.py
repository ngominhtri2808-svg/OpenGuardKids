
import uuid

from sqlalchemy import (
    Column,
    String,
    DateTime,
    ForeignKey,
    CheckConstraint,
    UniqueConstraint
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class Restriction(Base):
    __tablename__ = "restrictions"

    # Ràng buộc dữ liệu và tránh tạo quy tắc trùng
    __table_args__ = (
        CheckConstraint(
            "type IN ('app', 'domain')",
            name="ck_restriction_type"
        ),
        CheckConstraint(
            "action IN ('allow', 'block')",
            name="ck_restriction_action"
        ),
        UniqueConstraint(
            "policy_id",
            "type",
            "value",
            name="uq_restriction_policy_type_value"
        ),
    )

    # Khóa chính của quy tắc
    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    # Quy tắc thuộc chính sách nào
    policy_id = Column(
        String(36),
        ForeignKey("policies.id"),
        nullable=False,
        index=True
    )

    # Loại quy tắc: app hoặc domain
    type = Column(
        String(20),
        nullable=False
    )

    # Tên ứng dụng hoặc tên miền
    value = Column(
        String(255),
        nullable=False
    )

    # Hành động: allow hoặc block
    action = Column(
        String(10),
        nullable=False
    )

    # Thời điểm tạo quy tắc
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # Thời điểm cập nhật quy tắc
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    # Quan hệ với chính sách
    policy = relationship(
        "Policy",
        back_populates="restrictions"
    )
