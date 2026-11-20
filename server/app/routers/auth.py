from fastapi import APIRouter, Depends, HTTPException, status, Request, Response
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.core.security import create_access_token, validate_jwt_configuration, hash_secret, decode_access_token
from app.core.config import SESSION_COOKIE_SECURE
from app.dependencies.auth import get_current_parent, get_current_user
from app.dependencies.database import get_db
from app.models.user import User
from app.models.child import Child
from app.models import UserSession, LoginAttempt
from app.schemas.auth import (
    AccessTokenResponse,
    AuthenticatedUser,
    LoginRequest,
    RegisterRequest,
)
from app.services import auth_service


router = APIRouter(prefix="/auth", tags=["Authentication"])
_LOGIN_WINDOW_SECONDS = 60
_LOCK_SECONDS = 15 * 60


def _token_response(user: User, db: Session, response: Response) -> AccessTokenResponse:
    import secrets
    token = create_access_token(user_id=user.id, role=user.role)
    payload = decode_access_token(token)
    csrf = secrets.token_urlsafe(32)
    expiry = datetime.fromtimestamp(payload["exp"], timezone.utc).replace(tzinfo=None)
    db.add(UserSession(user_id=user.id, jti_hash=hash_secret(payload["jti"]), csrf_hash=hash_secret(csrf), expires_at=expiry))
    db.commit()
    response.set_cookie("ogk_session", token, max_age=43200, httponly=True, secure=SESSION_COOKIE_SECURE, samesite="lax", path="/")
    response.set_cookie("ogk_csrf", csrf, max_age=43200, httponly=False, secure=SESSION_COOKIE_SECURE, samesite="lax", path="/")
    return AccessTokenResponse(access_token=token)


@router.post(
    "/register",
    response_model=AccessTokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    data: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> AccessTokenResponse:
    try:
        validate_jwt_configuration()
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Backend chưa được cấu hình JWT_SECRET_KEY trong server/.env",
        ) from exc

    try:
        user = auth_service.register_parent(db, data=data)
    except auth_service.EmailAlreadyRegisteredError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email này đã được đăng ký",
        )
    return _token_response(user, db, response)


@router.post("/login", response_model=AccessTokenResponse)
def login(
    data: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AccessTokenResponse:
    ip = request.client.host if request.client else "unknown"
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    # Keep IP and account counters in separate namespaces and normalize email
    # so equivalent casing/whitespace always maps to the same account row.
    ip_key = hash_secret("ip:" + ip)
    account_key = hash_secret("account:" + ip + ":" + data.email.strip().lower())
    ip_attempt = db.query(LoginAttempt).filter(LoginAttempt.ip_key == ip_key).with_for_update().first()
    account_attempt = db.query(LoginAttempt).filter(LoginAttempt.ip_key == account_key).with_for_update().first()
    if account_attempt and account_attempt.locked_until and account_attempt.locked_until > now:
        raise HTTPException(429, "Tạm khóa đăng nhập 15 phút sau nhiều lần thử sai")
    attempts = [ip_attempt] if ip_attempt is account_attempt else [ip_attempt, account_attempt]
    for row in attempts:
        if row and row.window_started_at < now - timedelta(seconds=_LOGIN_WINDOW_SECONDS):
            row.failures = 0
            row.request_count = 0
            row.window_started_at = now
            row.locked_until = None
    if ip_attempt is None:
        ip_attempt = LoginAttempt(ip_key=ip_key, failures=0, request_count=0, window_started_at=now)
        db.add(ip_attempt)
    if account_attempt is None:
        account_attempt = LoginAttempt(ip_key=account_key, failures=0, request_count=0, window_started_at=now)
        db.add(account_attempt)
    ip_attempt.request_count += 1
    if account_attempt is not ip_attempt:
        account_attempt.request_count += 1
    if ip_attempt.request_count > 20:
        db.commit()
        raise HTTPException(429, "Quá nhiều lần đăng nhập từ địa chỉ IP này")
    try:
        validate_jwt_configuration()
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Backend chưa được cấu hình JWT_SECRET_KEY trong server/.env",
        ) from exc

    try:
        user = auth_service.authenticate_parent(db, data=data)
    except auth_service.InvalidCredentialsError:
        account_attempt.failures += 1
        if account_attempt.failures >= 5:
            account_attempt.locked_until = now + timedelta(seconds=_LOCK_SECONDS)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email hoặc mật khẩu không đúng",
            headers={"WWW-Authenticate": "Bearer"},
        )
    # Successful authentication clears only this account's failed-login
    # counter. Delete the loaded ORM instance so the session tracks the change
    # consistently (bulk DELETE can leave a stale tracked instance behind).
    # A newly created attempt row for a previously unseen account is still
    # pending in this transaction; there is nothing persisted to delete.
    if account_attempt in db and account_attempt not in db.new:
        db.delete(account_attempt)
    db.commit()
    return _token_response(user, db, response)


@router.get("/me", response_model=AuthenticatedUser)
def get_me(user: User = Depends(get_current_parent)) -> User:
    return user


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    token = request.cookies.get("ogk_session")
    if not token and request.headers.get("authorization", "").lower().startswith("bearer "):
        token = request.headers["authorization"].split(" ", 1)[1]
    if token:
        from app.core.security import decode_access_token
        payload = decode_access_token(token)
        db.query(UserSession).filter(UserSession.jti_hash == hash_secret(payload["jti"]), UserSession.user_id == user.id).update({"revoked_at": datetime.now(timezone.utc).replace(tzinfo=None)}, synchronize_session=False)
        db.commit()
    response.delete_cookie("ogk_session", path="/", secure=SESSION_COOKIE_SECURE, httponly=True, samesite="lax")
    response.delete_cookie("ogk_csrf", path="/", secure=SESSION_COOKIE_SECURE, httponly=False, samesite="lax")
    return None


@router.get("/me/child")
def get_child_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    child = db.query(Child).filter_by(user_id=user.id).first()
    if user.role != "child-view" or not child:
        raise HTTPException(403, "Tài khoản không gắn hồ sơ trẻ")
    return {"id": child.id, "name": child.name, "role": "child-view"}
