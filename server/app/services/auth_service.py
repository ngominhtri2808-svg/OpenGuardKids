from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models.user import User
from app.repositories import user_repository
from app.schemas.auth import LoginRequest, RegisterRequest


class EmailAlreadyRegisteredError(Exception):
    pass


class InvalidCredentialsError(Exception):
    pass


def register_parent(db: Session, *, data: RegisterRequest) -> User:
    if user_repository.get_user_by_email(db, email=data.email) is not None:
        raise EmailAlreadyRegisteredError

    try:
        user = user_repository.create_parent_user(
            db,
            email=data.email,
            hashed_password=hash_password(data.password),
        )
        db.commit()
        db.refresh(user)
        return user
    except IntegrityError as exc:
        db.rollback()
        raise EmailAlreadyRegisteredError from exc
    except Exception:
        db.rollback()
        raise


def authenticate_parent(db: Session, *, data: LoginRequest) -> User:
    user = user_repository.get_user_by_email(db, email=data.email)
    if (
        user is None
        or not user.is_active
        or user.role not in {"parent", "child-view"}
        or not verify_password(data.password, user.hashed_password)
    ):
        raise InvalidCredentialsError
    return user
