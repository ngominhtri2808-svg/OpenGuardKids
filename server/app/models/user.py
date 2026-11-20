
import uuid
from sqlalchemy import Column, String, Boolean, DateTime
from sqlalchemy.sql import func
from app.core.database import Base
from sqlalchemy.orm import relationship
from app.core.encrypted import EncryptedString
class User(Base):
    __tablename__ = "users"
    # Khóa chính của tài khoản
    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    # Email đăng nhập
    email = Column(
        EncryptedString(),
        nullable=False,
    )
    email_lookup = Column(String(64), unique=True, nullable=False, index=True)
    # Mật khẩu đã được băm
    hashed_password = Column(
        String(255),
        nullable=False
    )
    # Vai trò: parent, child-view, admin
    role = Column(
        String(30),
        nullable=False,
        default="parent"
    )
    # Trạng thái hoạt động của tài khoản
    is_active = Column(
        Boolean,
        nullable=False,
        default=True
    )
    # Thời gian tạo tài khoản
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
    # Thời gian cập nhật tài khoản
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )
    # Danh sách trẻ do phụ huynh quản lý
    children = relationship(
        "Child",
        foreign_keys="Child.parent_id",
        back_populates="parent"
    )

    # Hồ sơ trẻ gắn với tài khoản này (nếu là child-view)
    child_profile = relationship(
        "Child",
        foreign_keys="Child.user_id",
        back_populates="user",
        uselist=False
    )
    # Danh sách các lần đăng ký thiết bị do phụ huynh tạo
    device_enrollments = relationship(
        "DeviceEnrollment",
        back_populates="parent",
        foreign_keys="DeviceEnrollment.parent_id",
    )
    # Danh sách yêu cầu xin thêm giờ do phụ huynh xử lý
    reviewed_child_requests = relationship(
        "ChildRequest",
        back_populates="reviewer",
        foreign_keys="ChildRequest.reviewed_by",
    )
    # Danh sách nhật ký do tài khoản này thực hiện
    audit_logs = relationship(
        "AuditLog",
        back_populates="actor",
        foreign_keys="AuditLog.actor_user_id",
    )
