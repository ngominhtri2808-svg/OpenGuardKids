from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status, Request, Header
from sqlalchemy.orm import Session

from app.dependencies.auth import get_current_parent, get_current_child
from app.dependencies.database import get_db
from app.models import AuditLog, Child, ChildRequest, Device, DeviceCommand
from app.routers.devices import _device_from_access
from app.models.user import User
from app.schemas.child_request import ChildRequestCreate, ChildRequestRead, ChildRequestReview
from app.models.child import Child as ChildProfile

router = APIRouter(tags=["Child requests"])

@router.post("/devices/{device_id}/requests", response_model=ChildRequestRead, status_code=201)
def create_request(device_id: str, data: ChildRequestCreate, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Thiếu device bearer token")
    device = _device_from_access(db, authorization.split(" ", 1)[1])
    if device.id != device_id: raise HTTPException(403, "Token không thuộc thiết bị này")
    request = ChildRequest(device_id=device.id, child_id=device.child_id, requested_minutes=data.requested_minutes)
    db.add(request); db.commit(); db.refresh(request)
    return request

@router.post("/child/me/requests", response_model=ChildRequestRead, status_code=201)
def child_create_request(data: ChildRequestCreate, db: Session = Depends(get_db), child: ChildProfile = Depends(get_current_child)):
    device = db.query(Device).filter(Device.child_id == child.id, Device.is_active.is_(True)).order_by(Device.last_seen_at.desc()).first()
    if not device: raise HTTPException(409, "Chưa có thiết bị ghép nối")
    row = ChildRequest(child_id=child.id, device_id=device.id, requested_minutes=data.requested_minutes)
    db.add(row); db.commit(); db.refresh(row)
    return row

@router.get("/child/me/requests", response_model=list[ChildRequestRead])
def child_list_requests(db: Session = Depends(get_db), child: ChildProfile = Depends(get_current_child)):
    return db.query(ChildRequest).filter(ChildRequest.child_id == child.id).order_by(ChildRequest.created_at.desc()).limit(100).all()

@router.get("/children/{child_id}/requests", response_model=list[ChildRequestRead])
def list_requests(child_id: str, db: Session = Depends(get_db), parent: User = Depends(get_current_parent)):
    if not db.query(Child.id).filter(Child.id == child_id, Child.parent_id == parent.id).first(): raise HTTPException(404, "Không tìm thấy hồ sơ trẻ")
    return db.query(ChildRequest).filter(ChildRequest.child_id == child_id).order_by(ChildRequest.created_at.desc()).limit(300).all()

@router.patch("/children/{child_id}/requests/{request_id}", response_model=ChildRequestRead)
def review_request(child_id: str, request_id: str, data: ChildRequestReview, request: Request, db: Session = Depends(get_db), parent: User = Depends(get_current_parent)):
    if data.status not in {"approved", "rejected"}: raise HTTPException(422, "Trạng thái phải là approved hoặc rejected")
    row = db.query(ChildRequest).join(Child).filter(ChildRequest.id == request_id, ChildRequest.child_id == child_id, Child.parent_id == parent.id).first()
    if not row: raise HTTPException(404, "Không tìm thấy yêu cầu")
    if row.status != "pending": raise HTTPException(409, "Yêu cầu này đã được xử lý")
    old = {"status": row.status}
    row.status = data.status; row.reviewed_by = parent.id; row.reviewed_at = datetime.now(timezone.utc).replace(tzinfo=None)
    if data.status == "approved":
        command = DeviceCommand(device_id=row.device_id, command_type="add_time", payload={"minutes": row.requested_minutes}, idempotency_key=f"request:{row.id}", expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=5))
        db.add(command)
    db.add(AuditLog(actor_user_id=parent.id, child_id=child_id, action="child_request_reviewed", old_values=old, new_values={"status": data.status, "request_id": request_id}, ip_address=request.client.host if request.client else None))
    db.commit(); db.refresh(row)
    return row
