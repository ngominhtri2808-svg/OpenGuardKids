
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from app.core.config import DATABASE_URL


# 1. Cấu hình kết nối Database
connect_args = (
    {"check_same_thread": False}
    if DATABASE_URL.startswith("sqlite")
    else {}
)
# 2. Tạo Engine
engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args
)
# 3. Tạo SessionLocal
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)
# 4. Tạo Base cho các Model
Base = declarative_base()
