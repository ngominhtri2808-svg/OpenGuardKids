from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session

from app.dependencies.auth import get_current_parent
from app.dependencies.database import get_db
from app.models.user import User
from app.schemas.policy import PolicyCreate, PolicyRead
from app.schemas.policy_schedule import (
    EffectivePolicyScheduleRead,
    PolicyScheduleRead,
    PolicyScheduleReplace,
)
from app.services import policy_service
from app.models import AuditLog, Child, Restriction, PolicySchedule


router = APIRouter(prefix="/children/{child_id}/policies", tags=["Policies"])


def _not_found(exc: LookupError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=str(exc),
    )


@router.post("", response_model=PolicyRead, status_code=status.HTTP_201_CREATED)
def create_policy(
    child_id: str,
    data: PolicyCreate,
    request: Request,
    db: Session = Depends(get_db),
    parent: User = Depends(get_current_parent),
):
    try:
        old_policy = policy_service.get_effective_policy(db, child_id=child_id)
        old_values = ({"id": old_policy.id, "version": old_policy.version,
            "weekday_limit_minutes": old_policy.weekday_limit_minutes,
            "weekend_limit_minutes": old_policy.weekend_limit_minutes} if old_policy else None)
        policy = policy_service.create_policy(
            db,
            parent_id=parent.id,
            child_id=child_id,
            data=data,
        )
        db.add(AuditLog(actor_user_id=parent.id, child_id=child_id, action="policy_created", old_values=old_values, new_values={"policy_id": policy.id, "version": policy.version, "weekday_limit_minutes": policy.weekday_limit_minutes, "weekend_limit_minutes": policy.weekend_limit_minutes, "signature": policy.signature}, ip_address=request.client.host if request and request.client else None))
        db.commit()
        db.refresh(policy)
        return policy
    except LookupError as exc:
        raise _not_found(exc) from exc


@router.get("", response_model=list[PolicyRead])
def list_policies(
    child_id: str,
    db: Session = Depends(get_db),
    parent: User = Depends(get_current_parent),
):
    try:
        return policy_service.list_policies_for_child(
            db,
            parent_id=parent.id,
            child_id=child_id,
        )
    except LookupError as exc:
        raise _not_found(exc) from exc


@router.get("/effective", response_model=EffectivePolicyScheduleRead)
def get_effective_policy_schedule(
    child_id: str,
    at: datetime | None = None,
    db: Session = Depends(get_db),
    parent: User = Depends(get_current_parent),
):
    """Evaluate current policy slot; optional `at` must include a UTC offset."""
    if at is not None and at.utcoffset() is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Tham số at phải kèm offset múi giờ, ví dụ 2026-11-17T18:00:00Z",
        )
    try:
        return policy_service.get_effective_policy_schedule(
            db, parent_id=parent.id, child_id=child_id, at=at,
        )
    except LookupError as exc:
        raise _not_found(exc) from exc


@router.get("/effective/signed")
def get_signed_effective_policy(child_id: str, db: Session = Depends(get_db), parent: User = Depends(get_current_parent)):
    try:
        effective = policy_service.get_effective_policy_schedule(db, parent_id=parent.id, child_id=child_id)
    except LookupError as exc:
        raise _not_found(exc) from exc
    policy = effective["policy"]
    if policy.effective_from and policy.effective_from.tzinfo is None:
        policy.effective_from = policy.effective_from.replace(tzinfo=timezone.utc)
    canonical = policy_service.policy_signature_payload(db, policy)
    schedules = db.query(PolicySchedule).filter(PolicySchedule.policy_id == policy.id).order_by(PolicySchedule.day_of_week, PolicySchedule.slot_index).all()
    restrictions = db.query(Restriction).filter(Restriction.policy_id == policy.id).order_by(Restriction.type, Restriction.value).all()
    from app.core.security import sign_policy
    valid = bool(policy.signature and sign_policy(canonical) == policy.signature)
    return {"policy": policy, "schedule": schedules, "restrictions": restrictions, "signature": policy.signature, "signature_valid": valid}


@router.get("/{policy_id}/schedules", response_model=list[PolicyScheduleRead])
def list_policy_schedules(
    child_id: str,
    policy_id: str,
    db: Session = Depends(get_db),
    parent: User = Depends(get_current_parent),
):
    try:
        policy = policy_service.get_policy_for_parent(
            db,
            parent_id=parent.id,
            child_id=child_id,
            policy_id=policy_id,
        )
    except LookupError as exc:
        raise _not_found(exc) from exc
    return policy_service.get_policy_schedules(db, policy_id=policy.id)


@router.put(
    "/{policy_id}/schedules",
    response_model=list[PolicyScheduleRead],
)
def replace_policy_schedules(
    child_id: str,
    policy_id: str,
    data: PolicyScheduleReplace,
    request: Request,
    db: Session = Depends(get_db),
    parent: User = Depends(get_current_parent),
):
    try:
        current_policy = policy_service.get_policy_for_parent(db, parent_id=parent.id, child_id=child_id, policy_id=policy_id)
        old_version = current_policy.version
        old_slots = [{"day": s.day_of_week, "slot": s.slot_index, "allowed": s.is_allowed} for s in policy_service.get_policy_schedules(db, policy_id=policy_id)]
        rows = policy_service.replace_policy_schedules(
            db,
            parent_id=parent.id,
            child_id=child_id,
            policy_id=policy_id,
            schedules=data.schedules,
        )
        policy = policy_service.get_policy_for_parent(db, parent_id=parent.id, child_id=child_id, policy_id=policy_id)
        db.add(AuditLog(actor_user_id=parent.id, child_id=child_id, action="policy_schedule_replaced", old_values={"version": old_version, "slots": old_slots}, new_values={"policy_id": policy_id, "version": policy.version, "slots": [{"day": s.day_of_week, "slot": s.slot_index, "allowed": s.is_allowed} for s in rows], "signature": policy.signature}, ip_address=request.client.host if request.client else None))
        db.commit()
        rows = policy_service.get_policy_schedules(db, policy_id=policy_id)
        return rows
    except LookupError as exc:
        raise _not_found(exc) from exc
