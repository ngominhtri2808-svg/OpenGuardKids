from sqlalchemy import Column, String, Integer, DateTime
from sqlalchemy.sql import func

from app.core.database import Base


class LoginAttempt(Base):
    __tablename__ = "login_attempts"

    # Key is SHA-256(IP), so raw network addresses are not retained here.
    ip_key = Column(String(64), primary_key=True)
    failures = Column(Integer, nullable=False, default=0)
    request_count = Column(Integer, nullable=False, default=0)
    window_started_at = Column(DateTime(timezone=True), nullable=False)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
