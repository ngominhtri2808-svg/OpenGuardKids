from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models.child import Child
from app.models.policy import Policy
from app.models.policy_schedule import PolicySchedule
from app.schemas.policy import PolicyCreate
from app.schemas.policy_schedule import PolicyScheduleCreate
from app.core.security import sign_policy
from app.models.restriction import Restriction


def policy_signature_payload(db: Session, policy: Policy) -> dict:
    effective_from = policy.effective_from
    if effective_from is not None:
        if effective_from.tzinfo is None:
            effective_from = effective_from.replace(tzinfo=timezone.utc)
        effective_from = effective_from.astimezone(timezone.utc).isoformat()
    schedules = db.query(PolicySchedule).filter(PolicySchedule.policy_id == policy.id).order_by(PolicySchedule.day_of_week, PolicySchedule.slot_index).all()
    restrictions = db.query(Restriction).filter(Restriction.policy_id == policy.id).order_by(Restriction.type, Restriction.value).all()
    return {
        "child_id": policy.child_id,
        "version": policy.version,
        "weekday_limit_minutes": policy.weekday_limit_minutes,
        "weekend_limit_minutes": policy.weekend_limit_minutes,
        "effective_from": effective_from,
        "schedule": [{"day": row.day_of_week, "slot": row.slot_index, "allowed": row.is_allowed} for row in schedules],
        "restrictions": [{"type": row.type, "value": row.value, "action": row.action} for row in restrictions],
    }


def refresh_policy_signature(db: Session, policy: Policy) -> str:
    policy.signature = sign_policy(policy_signature_payload(db, policy))
    return policy.signature


def advance_policy_version(db: Session, policy: Policy) -> int:
    latest = db.query(func.max(Policy.version)).filter(Policy.child_id == policy.child_id).scalar() or 0
    policy.version = latest + 1
    db.flush()
    return policy.version


def _to_utc_naive(value: datetime) -> datetime:
    """Chuẩn hóa thời gian có múi giờ thành UTC-naive cho SQLite."""
    if value.utcoffset() is None:
        raise ValueError("Thời điểm phải có múi giờ")
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def create_policy(
    db: Session,
    *,
    parent_id: str,
    child_id: str,
    data: PolicyCreate,
) -> Policy:
    """Tạo phiên bản Policy mới cho trẻ mà phụ huynh đang quản lý."""
    child = (
        db.query(Child)
        .filter(
            Child.id == child_id,
            Child.parent_id == parent_id,
        )
        .first()
    )
    if child is None:
        raise LookupError("Không tìm thấy hồ sơ trẻ hoặc bạn không có quyền truy cập")

    latest_version = (
        db.query(func.max(Policy.version))
        .filter(Policy.child_id == child_id)
        .scalar()
        or 0
    )

    # Không gửi effective_from nghĩa là áp dụng từ thời điểm tạo.
    # Nếu gửi thời điểm có offset trong tương lai, policy chờ đến thời điểm đó.
    effective_from = data.effective_from or datetime.now(timezone.utc)

    policy = Policy(
        child_id=child_id,
        version=latest_version + 1,
        weekday_limit_minutes=data.weekday_limit_minutes,
        weekend_limit_minutes=data.weekend_limit_minutes,
        effective_from=_to_utc_naive(effective_from),
        is_active=True,
    )
    try:
        db.add(policy)
        db.flush()
        refresh_policy_signature(db, policy)
    except Exception:
        db.rollback()
        raise

    return policy


def get_effective_policy(
    db: Session,
    *,
    child_id: str,
    at: datetime | None = None,
) -> Policy | None:
    """Lấy policy đang có hiệu lực tại thời điểm chỉ định (mặc định là hiện tại)."""
    now = at or datetime.now(timezone.utc)
    now_utc_naive = _to_utc_naive(now)

    return (
        db.query(Policy)
        .filter(
            Policy.child_id == child_id,
            Policy.is_active.is_(True),
            or_(
                Policy.effective_from.is_(None),
                Policy.effective_from <= now_utc_naive,
            ),
        )
        .order_by(Policy.effective_from.desc(), Policy.version.desc())
        .first()
    )


def get_local_schedule_position(
    *,
    timezone_name: str,
    at: datetime | None = None,
) -> tuple[int, int]:
    """Convert an instant to the child's local weekday and 30-minute slot."""
    instant = at or datetime.now(timezone.utc)
    if instant.utcoffset() is None:
        raise ValueError("Thời điểm cần có múi giờ")

    local_time = instant.astimezone(ZoneInfo(timezone_name))
    day_of_week = local_time.weekday()  # Monday=0, Sunday=6
    slot_index = (local_time.hour * 60 + local_time.minute) // 30
    return day_of_week, slot_index


def get_effective_schedule_slot(
    db: Session,
    *,
    child_id: str,
    at: datetime | None = None,
) -> PolicySchedule | None:
    """Find the current policy's schedule row using the child's own timezone."""
    child = db.query(Child).filter(Child.id == child_id).first()
    if child is None:
        return None

    policy = get_effective_policy(db, child_id=child_id, at=at)
    if policy is None:
        return None

    instant = at or datetime.now(timezone.utc)
    day_of_week, slot_index = get_local_schedule_position(
        timezone_name=child.timezone_name,
        at=instant,
    )

    return (
        db.query(PolicySchedule)
        .filter(
            PolicySchedule.policy_id == policy.id,
            PolicySchedule.day_of_week == day_of_week,
            PolicySchedule.slot_index == slot_index,
        )
        .first()
    )


def _get_owned_child(db: Session, *, parent_id: str, child_id: str) -> Child:
    child = (
        db.query(Child)
        .filter(Child.id == child_id, Child.parent_id == parent_id)
        .first()
    )
    if child is None:
        raise LookupError("Không tìm thấy hồ sơ trẻ hoặc bạn không có quyền truy cập")
    return child


def list_policies_for_child(
    db: Session,
    *,
    parent_id: str,
    child_id: str,
) -> list[Policy]:
    _get_owned_child(db, parent_id=parent_id, child_id=child_id)
    return (
        db.query(Policy)
        .filter(Policy.child_id == child_id)
        .order_by(Policy.version.desc())
        .all()
    )


def get_policy_for_parent(
    db: Session,
    *,
    parent_id: str,
    child_id: str,
    policy_id: str,
) -> Policy:
    _get_owned_child(db, parent_id=parent_id, child_id=child_id)
    policy = (
        db.query(Policy)
        .filter(Policy.id == policy_id, Policy.child_id == child_id)
        .first()
    )
    if policy is None:
        raise LookupError("Không tìm thấy Policy của trẻ này")
    return policy


def replace_policy_schedules(
    db: Session,
    *,
    parent_id: str,
    child_id: str,
    policy_id: str,
    schedules: list[PolicyScheduleCreate],
) -> list[PolicySchedule]:
    policy = get_policy_for_parent(
        db,
        parent_id=parent_id,
        child_id=child_id,
        policy_id=policy_id,
    )

    try:
        db.query(PolicySchedule).filter(
            PolicySchedule.policy_id == policy.id
        ).delete(synchronize_session=False)
        rows = [
            PolicySchedule(
                policy_id=policy.id,
                day_of_week=item.day_of_week,
                slot_index=item.slot_index,
                is_allowed=item.is_allowed,
            )
            for item in schedules
        ]
        db.add_all(rows)
        advance_policy_version(db, policy)
        db.flush()
        refresh_policy_signature(db, policy)
        return get_policy_schedules(db, policy_id=policy.id)
    except Exception:
        db.rollback()
        raise


def get_policy_schedules(
    db: Session,
    *,
    policy_id: str,
) -> list[PolicySchedule]:
    return (
        db.query(PolicySchedule)
        .filter(PolicySchedule.policy_id == policy_id)
        .order_by(
            PolicySchedule.day_of_week.asc(),
            PolicySchedule.slot_index.asc(),
        )
        .all()
    )


def get_effective_policy_schedule(
    db: Session,
    *,
    parent_id: str,
    child_id: str,
    at: datetime | None = None,
) -> dict:
    child = _get_owned_child(db, parent_id=parent_id, child_id=child_id)
    instant = at or datetime.now(timezone.utc)
    policy = get_effective_policy(db, child_id=child_id, at=instant)
    if policy is None:
        raise LookupError("Trẻ hiện chưa có Policy đang có hiệu lực")

    day_of_week, slot_index = get_local_schedule_position(
        timezone_name=child.timezone_name,
        at=instant,
    )
    schedule = get_effective_schedule_slot(
        db,
        child_id=child_id,
        at=instant,
    )
    return {
        "child_id": child.id,
        "timezone_name": child.timezone_name,
        "evaluated_at_utc": instant.astimezone(timezone.utc),
        "local_day_of_week": day_of_week,
        "local_slot_index": slot_index,
        "policy": policy,
        "schedule": schedule,
    }
