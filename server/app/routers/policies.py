from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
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
    db: Session = Depends(get_db),
    parent: User = Depends(get_current_parent),
):
    try:
        return policy_service.create_policy(
            db,
            parent_id=parent.id,
            child_id=child_id,
            data=data,
        )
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
            db,
            parent_id=parent.id,
            child_id=child_id,
            at=at,
        )
    except LookupError as exc:
        raise _not_found(exc) from exc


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
    db: Session = Depends(get_db),
    parent: User = Depends(get_current_parent),
):
    try:
        return policy_service.replace_policy_schedules(
            db,
            parent_id=parent.id,
            child_id=child_id,
            policy_id=policy_id,
            schedules=data.schedules,
        )
    except LookupError as exc:
        raise _not_found(exc) from exc
