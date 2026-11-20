from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import secrets

import jwt
from pwdlib import PasswordHash

from app.core.config import JWT_SECRET_KEY, POLICY_SIGNING_KEY, DATA_ENCRYPTION_KEY


_password_hash = PasswordHash.recommended()
_JWT_ALGORITHM = "HS256"
_ACCESS_TOKEN_MINUTES = 12 * 60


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
        "jti": secrets.token_urlsafe(24),
        "iat": now,
        "exp": now + timedelta(minutes=_ACCESS_TOKEN_MINUTES),
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=_JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    validate_jwt_configuration()

    return jwt.decode(token, JWT_SECRET_KEY, algorithms=[_JWT_ALGORITHM])


def sign_policy(policy_payload: dict) -> str:
    key = POLICY_SIGNING_KEY
    if not key or len(key) < 32:
        raise RuntimeError("POLICY_SIGNING_KEY cần tối thiểu 32 ký tự")
    canonical = json.dumps(policy_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return hmac.new(key.encode(), canonical, hashlib.sha256).hexdigest()


def hash_secret(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def create_device_token(*, device_id: str, token_type: str, expires_at: datetime) -> str:
    validate_jwt_configuration()
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": device_id, "typ": token_type, "iat": now, "exp": expires_at}, JWT_SECRET_KEY, algorithm=_JWT_ALGORITHM)


def encrypt_sensitive(value: str) -> str:
    """AES-GCM encrypted value, encoded as v1:<nonce>:<ciphertext> in base64."""
    import base64
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    if not DATA_ENCRYPTION_KEY:
        raise RuntimeError("DATA_ENCRYPTION_KEY chưa được cấu hình")
    key = _encryption_key()
    nonce = secrets.token_bytes(12)
    ciphertext = AESGCM(key).encrypt(nonce, value.encode(), None)
    return "v1:" + base64.urlsafe_b64encode(nonce).decode().rstrip("=") + ":" + base64.urlsafe_b64encode(ciphertext).decode().rstrip("=")


def decrypt_sensitive(value: str) -> str:
    import base64
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    if not DATA_ENCRYPTION_KEY:
        raise RuntimeError("DATA_ENCRYPTION_KEY chưa được cấu hình")
    key = _encryption_key()
    try:
        version, nonce_value, ciphertext_value = value.split(":", 2)
        if version != "v1":
            raise ValueError("Phiên bản mã hóa không được hỗ trợ")
        nonce = base64.urlsafe_b64decode(nonce_value + "=" * (-len(nonce_value) % 4))
        ciphertext = base64.urlsafe_b64decode(ciphertext_value + "=" * (-len(ciphertext_value) % 4))
        return AESGCM(key).decrypt(nonce, ciphertext, None).decode()
    except Exception as exc:
        raise ValueError("Không thể giải mã dữ liệu; kiểm tra khóa hoặc dữ liệu đã bị sửa") from exc


def _encryption_key() -> bytes:
    import base64
    if not DATA_ENCRYPTION_KEY:
        raise RuntimeError("DATA_ENCRYPTION_KEY chưa được cấu hình")
    try:
        key = base64.urlsafe_b64decode(DATA_ENCRYPTION_KEY + "=" * (-len(DATA_ENCRYPTION_KEY) % 4))
    except Exception as exc:
        raise RuntimeError("DATA_ENCRYPTION_KEY phải là khóa AES base64url") from exc
    if len(key) not in {16, 24, 32}:
        raise RuntimeError("DATA_ENCRYPTION_KEY phải giải mã thành 16, 24 hoặc 32 byte")
    return key


def validate_encryption_configuration() -> None:
    _encryption_key()
