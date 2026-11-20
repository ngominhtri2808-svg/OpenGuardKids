from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session

from app.dependencies.auth import get_current_parent
from app.dependencies.database import get_db
from app.models.user import User
from app.schemas.child import ChildCreate, ChildRead, ChildTimezoneUpdate
from app.services import child_service
from pydantic import BaseModel, Field
from app.core.security import hash_password, hash_secret
from app.models.child import Child
from app.models.audit_log import AuditLog

class ChildAccountCreate(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=10, max_length=128)


router = APIRouter(prefix="/children", tags=["Children"])


@router.post(
    "",
    response_model=ChildRead,
    status_code=status.HTTP_201_CREATED,
)
def create_child(
    data: ChildCreate,
    request: Request,
    db: Session = Depends(get_db),
    parent: User = Depends(get_current_parent),
):
    child = child_service.create_child(db, parent_id=parent.id, data=data)
    db.add(AuditLog(actor_user_id=parent.id, child_id=child.id, action="child_profile_created", new_values={"name": child.name, "timezone_name": child.timezone_name}, ip_address=request.client.host if request.client else None))
    db.commit()
    db.refresh(child)
    return child


@router.get("", response_model=list[ChildRead])
def list_children(
    db: Session = Depends(get_db),
    parent: User = Depends(get_current_parent),
):
    return child_service.list_children(db, parent_id=parent.id)


@router.patch("/{child_id}/timezone", response_model=ChildRead)
def update_child_timezone(
    child_id: str,
    data: ChildTimezoneUpdate,
    request: Request,
    db: Session = Depends(get_db),
    parent: User = Depends(get_current_parent),
):
    try:
        old_child = db.query(Child).filter(Child.id == child_id, Child.parent_id == parent.id).first()
        old_timezone = old_child.timezone_name if old_child else None
        child = child_service.update_child_timezone(
            db,
            parent_id=parent.id,
            child_id=child_id,
            data=data,
        )
        db.add(AuditLog(actor_user_id=parent.id, child_id=child.id, action="child_timezone_updated", old_values={"timezone_name": old_timezone}, new_values={"timezone_name": child.timezone_name}, ip_address=request.client.host if request.client else None))
        db.commit()
        db.refresh(child)
        return child
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post("/{child_id}/account", status_code=201)
def create_child_account(child_id: str, data: ChildAccountCreate, request: Request, db: Session = Depends(get_db), parent: User = Depends(get_current_parent)):
    child = db.query(Child).filter(Child.id == child_id, Child.parent_id == parent.id).first()
    if not child: raise HTTPException(404, "Không tìm thấy hồ sơ trẻ")
    email = data.email.strip().lower()
    if db.query(User).filter(User.email_lookup == hash_secret(email)).first(): raise HTTPException(409, "Email đã được sử dụng")
    user = User(email=email, email_lookup=hash_secret(email), hashed_password=hash_password(data.password), role="child-view", is_active=True)
    db.add(user); db.flush(); child.user_id = user.id
    db.add(AuditLog(actor_user_id=parent.id, child_id=child.id, action="child_view_account_created", new_values={"role": "child-view", "email": email}, ip_address=request.client.host if request.client else None))
    db.commit()
    return {"id": user.id, "email": user.email, "role": user.role}
