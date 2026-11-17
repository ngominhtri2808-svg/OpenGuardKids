from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.core.config import JWT_SECRET_KEY


_password_hash = PasswordHash.recommended()
_JWT_ALGORITHM = "HS256"
_ACCESS_TOKEN_MINUTES = 60


def validate_jwt_configuration() -> None:
    if not JWT_SECRET_KEY or len(JWT_SECRET_KEY) < 32:
        raise RuntimeError(
            "JWT_SECRET_KEY chưa được cấu hình hoặc ngắn hơn 32 ký tự"
        )


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return _password_hash.verify(password, hashed_password)


def create_access_token(*, user_id: str, role: str) -> str:
    validate_jwt_configuration()

    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "role": role,
        "iat": now,
        "exp": now + timedelta(minutes=_ACCESS_TOKEN_MINUTES),
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=_JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    validate_jwt_configuration()

    return jwt.decode(token, JWT_SECRET_KEY, algorithms=[_JWT_ALGORITHM])
