import jwt
import hmac
from datetime import datetime, timezone
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token, hash_secret
from app.dependencies.database import get_db
from app.models.user import User
from app.repositories import user_repository
from app.models.child import Child
from app.models.user_session import UserSession


_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token đăng nhập không hợp lệ hoặc đã hết hạn",
        headers={"WWW-Authenticate": "Bearer"},
    )
    cookie_token = request.cookies.get("ogk_session")
    token = cookie_token or (credentials.credentials if credentials else None)
    if token is None:
        raise unauthorized

    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")
        if not isinstance(user_id, str):
            raise unauthorized
    except (jwt.InvalidTokenError, ValueError):
        raise unauthorized

    user = user_repository.get_user_by_id(db, user_id=user_id)
    if user is None or not user.is_active:
        raise unauthorized
    jti = payload.get("jti")
    session = None
    if not isinstance(jti, str):
        raise unauthorized
    session = db.query(UserSession).filter(UserSession.jti_hash == hash_secret(jti), UserSession.user_id == user.id, UserSession.revoked_at.is_(None)).first()
    if not session or session.expires_at <= datetime.now(timezone.utc).replace(tzinfo=None):
        raise unauthorized
    if cookie_token and request.method not in {"GET", "HEAD", "OPTIONS"}:
        cookie_csrf = request.cookies.get("ogk_csrf", "")
        header_csrf = request.headers.get("x-csrf-token", "")
        if not cookie_csrf or not header_csrf or not hmac.compare_digest(cookie_csrf, header_csrf):
            raise HTTPException(status_code=403, detail="CSRF token không hợp lệ")
        if not session or session.csrf_hash != hash_secret(cookie_csrf):
            raise HTTPException(status_code=403, detail="CSRF session không hợp lệ")
    return user


def get_current_parent(user: User = Depends(get_current_user)) -> User:
    if user.role != "parent":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ tài khoản phụ huynh được phép thực hiện thao tác này",
        )
    return user


def get_current_child(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Child:
    if user.role != "child-view":
        raise HTTPException(status_code=403, detail="Chỉ tài khoản xem của trẻ được phép")
    child = db.query(Child).filter(Child.user_id == user.id, Child.is_active.is_(True)).first()
    if child is None:
        raise HTTPException(status_code=403, detail="Tài khoản chưa gắn với hồ sơ trẻ")
    return child
