from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import DATABASE_URL
from app.core.database import Base

# Nạp toàn bộ model để các bảng được đăng ký vào Base.metadata trước khi
# Alembic so sánh model với database.
from app.models.activity import Activity  # noqa: F401
from app.models.audit_log import AuditLog  # noqa: F401
from app.models.child import Child  # noqa: F401
from app.models.child_request import ChildRequest  # noqa: F401
from app.models.device import Device  # noqa: F401
from app.models.device_command import DeviceCommand  # noqa: F401
from app.models.device_enrollment import DeviceEnrollment  # noqa: F401
from app.models.device_token import DeviceToken  # noqa: F401
from app.models.policy import Policy  # noqa: F401
from app.models.policy_schedule import PolicySchedule  # noqa: F401
from app.models.restriction import Restriction  # noqa: F401
from app.models.user import User  # noqa: F401


config = context.config

# Lấy cùng DATABASE_URL mà ứng dụng đang dùng. Dấu % cần escape vì Config
# của Alembic dùng phép nội suy chuỗi.
config.set_main_option("sqlalchemy.url", DATABASE_URL.replace("%", "%%"))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=url.startswith("sqlite"),
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}) or {},
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=connection.dialect.name == "sqlite",
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
