from sqlalchemy.orm import Session

from app.models.user import User
from app.core.security import hash_secret


def get_user_by_email(db: Session, *, email: str) -> User | None:
    return db.query(User).filter(User.email_lookup == hash_secret(email.strip().lower())).first()


def get_user_by_id(db: Session, *, user_id: str) -> User | None:
    return db.query(User).filter(User.id == user_id).first()


def create_parent_user(
    db: Session,
    *,
    email: str,
    hashed_password: str,
) -> User:
    user = User(
        email=email,
        email_lookup=hash_secret(email.strip().lower()),
        hashed_password=hashed_password,
        role="parent",
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user
