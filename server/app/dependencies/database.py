
from collections.abc import Generator

from sqlalchemy.orm import Session

from app.core.database import SessionLocal


def get_db() -> Generator[Session, None, None]:
    # 1. Tạo một Session mới
    db = SessionLocal()
    try:
        # 2. Cung cấp Session cho API sử dụng
        yield db
    finally:
        # 3. Đảm bảo đóng Session sau khi API hoàn thành
        db.close()
