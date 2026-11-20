
import uuid

from sqlalchemy import (
    Column,
    String,
    Integer,
    Boolean,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class Policy(Base):
    __tablename__ = "policies"
    __table_args__ = (
        UniqueConstraint(
            "child_id",
            "version",
            name="uq_policy_child_version"
        ),
        CheckConstraint(
        "weekday_limit_minutes >= 0",
        name="ck_policy_weekday_limit_nonnegative",
        ),
        CheckConstraint(
        "weekend_limit_minutes >= 0",
        name="ck_policy_weekend_limit_nonnegative",
        ),
    )   
    # Khóa chính của chính sách
    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    # Chính sách thuộc về trẻ nào
    child_id = Column(
        String(36),
        ForeignKey("children.id"),
        nullable=False,
        index=True
    )

    # Phiên bản chính sách
    version = Column(
        Integer,
        nullable=False,
        default=1
    )

    # Hạn mức mỗi ngày từ thứ Hai đến thứ Sáu, tính bằng phút
    weekday_limit_minutes = Column(
        Integer,
        nullable=False,
        default=120,
    )

    # Hạn mức mỗi ngày thứ Bảy và Chủ nhật, tính bằng phút
    weekend_limit_minutes = Column(
        Integer,
        nullable=False,
        default=120,
    )

    # Policy còn được bật hay đã bị hủy; policy lên lịch vẫn có thể True.
    # Policy đang có hiệu lực được xác định thêm bằng effective_from.
    is_active = Column(
        Boolean,
        nullable=False,
        default=True
    )

    # Thời điểm bắt đầu áp dụng
    effective_from = Column(
        DateTime(timezone=True),
        nullable=True
    )

    # Thời điểm tạo chính sách
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # Thời điểm cập nhật chính sách
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    # HMAC-SHA256 trên bản biểu diễn policy chuẩn hóa; agent kiểm tra trước khi áp dụng.
    signature = Column(String(64), nullable=True)

    # Quan hệ với hồ sơ trẻ
    child = relationship(
        "Child",
        back_populates="policies"
    )
    # Danh sách sự kiện liên quan đến chính sách
    activities = relationship(
        "Activity",
        back_populates="policy"
    )
    # Danh sách quy tắc trong chính sách
    restrictions = relationship(
        "Restriction",
        back_populates="policy"
    )    
    # Lịch sử dụng máy tính của phiên bản chính sách
    schedules = relationship(
        "PolicySchedule",
        back_populates="policy",
    )
