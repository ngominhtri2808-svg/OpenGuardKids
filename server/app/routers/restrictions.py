from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session

from app.dependencies.auth import get_current_parent
from app.dependencies.database import get_db
from app.models.user import User
from app.models import AuditLog, Policy, Restriction
from app.models.child import Child
from app.schemas.restriction import RestrictionCreate, RestrictionRead
from app.services import restriction_service

router = APIRouter(prefix="/policies/{policy_id}/restrictions", tags=["Restrictions"])


@router.post("", response_model=RestrictionRead, status_code=status.HTTP_201_CREATED)
def create_restriction(policy_id: str, data: RestrictionCreate, request: Request, db: Session = Depends(get_db), parent: User = Depends(get_current_parent)):
    try:
        policy_before = db.query(Policy).join(Child).filter(Policy.id == policy_id, Child.parent_id == parent.id).first()
        if policy_before is None:
            raise LookupError("Không tìm thấy chính sách hoặc bạn không có quyền truy cập")
        old_version = policy_before.version
        row = restriction_service.create_restriction(db, parent_id=parent.id, policy_id=policy_id, data=data)
        policy = db.query(Policy).filter(Policy.id == policy_id).first()
        db.add(AuditLog(actor_user_id=parent.id, child_id=policy.child_id if policy else None, action="restriction_created", old_values={"policy_version": old_version}, new_values={"policy_id": policy_id, "policy_version": policy.version if policy else None, "type": row.type, "value": row.value, "action": row.action}, ip_address=request.client.host if request.client else None))
        db.commit()
        db.refresh(row)
        return row
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("", response_model=list[RestrictionRead])
def list_restrictions(policy_id: str, db: Session = Depends(get_db), parent: User = Depends(get_current_parent)):
    try:
        return restriction_service.list_restrictions(db, parent_id=parent.id, policy_id=policy_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/{restriction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_restriction(policy_id: str, restriction_id: str, request: Request, db: Session = Depends(get_db), parent: User = Depends(get_current_parent)):
    policy = db.query(Policy).join(Child).filter(Policy.id == policy_id, Child.parent_id == parent.id).first()
    if not policy:
        raise HTTPException(404, "Không tìm thấy chính sách hoặc bạn không có quyền truy cập")
    row = db.query(Restriction).filter(Restriction.id == restriction_id, Restriction.policy_id == policy.id).first()
    if not row:
        raise HTTPException(404, "Không tìm thấy quy tắc")
    old = {"policy_version": policy.version, "type": row.type, "value": row.value, "action": row.action}
    db.delete(row)
    from app.services.policy_service import advance_policy_version, refresh_policy_signature
    advance_policy_version(db, policy)
    refresh_policy_signature(db, policy)
    db.add(AuditLog(actor_user_id=parent.id, child_id=policy.child_id, action="restriction_deleted", old_values=old, new_values={"policy_version": policy.version, "restriction_id": restriction_id}, ip_address=request.client.host if request.client else None))
    db.commit()
    return None
