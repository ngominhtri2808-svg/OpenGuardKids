from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import create_access_token, validate_jwt_configuration
from app.dependencies.auth import get_current_parent
from app.dependencies.database import get_db
from app.models.user import User
from app.schemas.auth import (
    AccessTokenResponse,
    AuthenticatedUser,
    LoginRequest,
    RegisterRequest,
)
from app.services import auth_service


router = APIRouter(prefix="/auth", tags=["Authentication"])


def _token_response(user: User) -> AccessTokenResponse:
    return AccessTokenResponse(
        access_token=create_access_token(user_id=user.id, role=user.role)
    )


@router.post(
    "/register",
    response_model=AccessTokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    data: RegisterRequest,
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
    return _token_response(user)


@router.post("/login", response_model=AccessTokenResponse)
def login(
    data: LoginRequest,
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
        user = auth_service.authenticate_parent(db, data=data)
    except auth_service.InvalidCredentialsError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email hoặc mật khẩu không đúng",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _token_response(user)


@router.get("/me", response_model=AuthenticatedUser)
def get_me(user: User = Depends(get_current_parent)) -> User:
    return user
