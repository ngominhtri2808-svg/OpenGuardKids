from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Header, Request
from sqlalchemy import func
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.dependencies.auth import get_current_parent, get_current_child
from app.routers.devices import _device_from_access
from app.dependencies.database import get_db
from app.models import Activity, AuditLog, Child, ChildRequest, Device, Policy, DeviceCommand, DeviceToken
from app.models.policy_schedule import PolicySchedule
from app.models.restriction import Restriction
from app.models.user import User
from app.schemas.activity import ActivityIngest, ActivityRead

router = APIRouter(tags=["Activities"])

@router.post("/devices/{device_id}/events", response_model=list[ActivityRead], status_code=201)
def ingest_events(device_id: str, events: list[ActivityIngest], authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    if len(events) > 500:
        raise HTTPException(413, "Tối đa 500 sự kiện mỗi lô")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Thiếu device bearer token")
    device = _device_from_access(db, authorization.split(" ", 1)[1])
    if device.id != device_id: raise HTTPException(403, "Token không thuộc thiết bị này")
    saved = []
    for event in events:
        if event.child_id != device.child_id:
            raise HTTPException(422, "Sự kiện không thuộc hồ sơ trẻ của thiết bị")
        if event.policy_id and not db.query(Policy.id).filter(Policy.id == event.policy_id, Policy.child_id == device.child_id).first():
            raise HTTPException(422, "Policy không thuộc hồ sơ trẻ của thiết bị")
        row = db.query(Activity).filter(Activity.device_id == device_id, Activity.event_id == event.event_id).first()
        if row:
            saved.append(row)
            continue
        ts = event.ts
        if ts.utcoffset() is None:
            raise HTTPException(422, "ts phải có múi giờ")
        row = Activity(device_id=device_id, child_id=device.child_id, event_id=event.event_id, ts=ts.astimezone(timezone.utc).replace(tzinfo=None), type=event.type, subject=event.subject, duration_sec=event.duration_sec, policy_id=event.policy_id)
        try:
            with db.begin_nested():
                db.add(row)
                db.flush()
            saved.append(row)
        except IntegrityError:
            existing = db.query(Activity).filter(Activity.device_id == device_id, Activity.event_id == event.event_id).first()
            if existing is None:
                db.rollback()
                raise
            saved.append(existing)
    db.commit()
    for row in saved:
        db.refresh(row)
    return saved

@router.get("/children/{child_id}/activities", response_model=list[ActivityRead])
def list_activities(child_id: str, start: datetime | None = None, end: datetime | None = None, limit: int = 500, db: Session = Depends(get_db), parent: User = Depends(get_current_parent)):
    if not db.query(Child.id).filter(Child.id == child_id, Child.parent_id == parent.id).first():
        raise HTTPException(404, "Không tìm thấy hồ sơ trẻ")
    q = db.query(Activity).filter(Activity.child_id == child_id).order_by(Activity.ts.desc()).limit(min(max(limit, 1), 1000))
    if start:
        if start.utcoffset() is None: raise HTTPException(422, "start phải có múi giờ")
        q = q.filter(Activity.ts >= start.astimezone(timezone.utc).replace(tzinfo=None))
    if end:
        if end.utcoffset() is None: raise HTTPException(422, "end phải có múi giờ")
        q = q.filter(Activity.ts < end.astimezone(timezone.utc).replace(tzinfo=None))
    return q.all()

@router.get("/child/me/activities", response_model=list[ActivityRead])
def child_activities(db: Session = Depends(get_db), child: Child = Depends(get_current_child)):
    return db.query(Activity).filter(Activity.child_id == child.id).order_by(Activity.ts.desc()).limit(300).all()

@router.get("/child/me/reports/summary")
def child_report_summary(db: Session = Depends(get_db), child: Child = Depends(get_current_child)):
    return _build_report_summary(child.id, 7, db)

@router.get("/child/me/audit")
def child_audit(db: Session = Depends(get_db), child: Child = Depends(get_current_child)):
    return db.query(AuditLog).filter(AuditLog.child_id == child.id).order_by(AuditLog.created_at.desc()).limit(300).all()


@router.get("/children/{child_id}/reports/summary")
def report_summary(child_id: str, days: int = 7, db: Session = Depends(get_db), parent: User = Depends(get_current_parent)):
    child = db.query(Child).filter(Child.id == child_id, Child.parent_id == parent.id).first()
    if not child: raise HTTPException(404, "Không tìm thấy hồ sơ trẻ")
    return _build_report_summary(child_id, days, db)

def _build_report_summary(child_id: str, days: int, db: Session):
    days = min(max(days, 1), 90)
    since = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)
    base = db.query(Activity).filter(Activity.child_id == child_id, Activity.ts >= since)
    daily = db.query(func.date(Activity.ts).label("day"), func.sum(Activity.duration_sec).label("duration_sec")).filter(Activity.child_id == child_id, Activity.ts >= since, Activity.type == "app_stop", Activity.duration_sec.isnot(None)).group_by(func.date(Activity.ts)).order_by(func.date(Activity.ts)).all()
    apps = base.filter(Activity.subject.isnot(None), Activity.type.in_(["app_start", "app_stop"])).with_entities(Activity.subject, func.sum(Activity.duration_sec)).group_by(Activity.subject).order_by(func.sum(Activity.duration_sec).desc()).limit(10).all()
    domains = base.filter(Activity.subject.isnot(None), Activity.type == "domain_query").with_entities(Activity.subject, func.count()).group_by(Activity.subject).order_by(func.count().desc()).limit(10).all()
    blocked = base.filter(Activity.type.in_(["blocked_app", "blocked_domain"])).count()
    return {"child_id": child_id, "days": days, "daily_usage": [{"day": str(d), "duration_sec": n or 0} for d,n in daily], "top_apps": [{"subject": s, "duration_sec": n or 0} for s,n in apps], "top_domains": [{"subject": s, "queries": n} for s,n in domains], "blocked_count": blocked}

@router.get("/children/{child_id}/audit", response_model=list)
def list_child_audit(child_id: str, db: Session = Depends(get_db), parent: User = Depends(get_current_parent)):
    if not db.query(Child.id).filter(Child.id == child_id, Child.parent_id == parent.id).first():
        raise HTTPException(404, "Không tìm thấy hồ sơ trẻ")
    return db.query(AuditLog).filter(AuditLog.child_id == child_id).order_by(AuditLog.created_at.desc()).limit(500).all()

@router.delete("/children/{child_id}/data", status_code=204)
def delete_child_data(child_id: str, request: Request, db: Session = Depends(get_db), parent: User = Depends(get_current_parent)):
    child = db.query(Child).filter(Child.id == child_id, Child.parent_id == parent.id).first()
    if not child: raise HTTPException(404, "Không tìm thấy hồ sơ trẻ")
    # Keep an audit marker without event payload so the purge itself stays explainable.
    db.query(Activity).filter(Activity.child_id == child_id).delete(synchronize_session=False)
    db.query(AuditLog).filter(AuditLog.child_id == child_id).delete(synchronize_session=False)
    db.query(ChildRequest).filter(ChildRequest.child_id == child_id).delete(synchronize_session=False)
    db.query(DeviceCommand).filter(DeviceCommand.device_id.in_(db.query(Device.id).filter(Device.child_id == child_id))).delete(synchronize_session=False)
    db.query(DeviceToken).filter(DeviceToken.device_id.in_(db.query(Device.id).filter(Device.child_id == child_id))).delete(synchronize_session=False)
    db.add(AuditLog(actor_user_id=parent.id, child_id=child_id, action="child_data_deleted", new_values={"deleted": ["activities", "audit_logs", "child_requests", "device_tokens", "device_commands"]}, ip_address=request.client.host if request.client else None))
    db.commit()
    return None


@router.get("/child/me/policy")
def child_current_policy(db: Session = Depends(get_db), child: Child = Depends(get_current_child)):
    from app.services.policy_service import get_effective_policy, policy_signature_payload
    from app.core.security import sign_policy
    policy = get_effective_policy(db, child_id=child.id)
    if not policy:
        return {"policy": None, "schedule": [], "restrictions": []}
    schedules = db.query(PolicySchedule).filter(PolicySchedule.policy_id == policy.id).order_by(PolicySchedule.day_of_week, PolicySchedule.slot_index).all()
    restrictions = db.query(Restriction).filter(Restriction.policy_id == policy.id).order_by(Restriction.type, Restriction.value).all()
    return {"policy": policy, "schedule": schedules, "restrictions": restrictions,
            "signature": policy.signature,
            "signature_valid": bool(policy.signature and sign_policy(policy_signature_payload(db, policy)) == policy.signature)}


@router.get("/children/{child_id}/policy-history")
def policy_history(child_id: str, db: Session = Depends(get_db), parent: User = Depends(get_current_parent)):
    if not db.query(Child.id).filter(Child.id == child_id, Child.parent_id == parent.id).first():
        raise HTTPException(404, "Không tìm thấy hồ sơ trẻ")
    return db.query(AuditLog).filter(AuditLog.child_id == child_id, AuditLog.action.like("policy%") | AuditLog.action.like("restriction%")).order_by(AuditLog.created_at.desc()).limit(500).all()
