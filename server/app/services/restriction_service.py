from sqlalchemy.orm import Session

from app.models.child import Child
from app.models.policy import Policy
from app.models.restriction import Restriction
from app.schemas.restriction import RestrictionCreate


def create_restriction(db: Session, *, parent_id: str, policy_id: str, data: RestrictionCreate) -> Restriction:
    policy = db.query(Policy).join(Child).filter(Policy.id == policy_id, Child.parent_id == parent_id).first()
    if policy is None:
        raise LookupError("Không tìm thấy chính sách hoặc bạn không có quyền truy cập")
    row = Restriction(policy_id=policy_id, type=data.type, value=data.value.strip().lower() if data.type == "domain" else data.value.strip(), action=data.action)
    try:
        db.add(row)
        db.flush()
        # Cập nhật chữ ký toàn vẹn với toàn bộ danh sách quy tắc hiện hành.
        from app.services.policy_service import advance_policy_version, refresh_policy_signature
        advance_policy_version(db, policy)
        refresh_policy_signature(db, policy)
        db.flush()
        return row
    except Exception:
        db.rollback()
        raise


def list_restrictions(db: Session, *, parent_id: str, policy_id: str) -> list[Restriction]:
    policy = db.query(Policy).join(Child).filter(Policy.id == policy_id, Child.parent_id == parent_id).first()
    if policy is None:
        raise LookupError("Không tìm thấy chính sách hoặc bạn không có quyền truy cập")
    return db.query(Restriction).filter(Restriction.policy_id == policy_id).order_by(Restriction.type, Restriction.value).all()
