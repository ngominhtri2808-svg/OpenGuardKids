from sqlalchemy.orm import Session

from app.models.child import Child
from app.repositories import child_repository
from app.schemas.child import ChildCreate, ChildTimezoneUpdate


def create_child(
    db: Session,
    *,
    parent_id: str,
    data: ChildCreate,
) -> Child:
    child = child_repository.create_child(
        db,
        parent_id=parent_id,
        name=data.name,
        date_of_birth=data.date_of_birth,
        timezone_name=data.timezone_name,
    )
    db.flush()
    return child


def list_children(db: Session, *, parent_id: str) -> list[Child]:
    return child_repository.list_children_for_parent(db, parent_id=parent_id)


def update_child_timezone(
    db: Session,
    *,
    parent_id: str,
    child_id: str,
    data: ChildTimezoneUpdate,
) -> Child:
    child = child_repository.get_child_for_parent(
        db,
        parent_id=parent_id,
        child_id=child_id,
    )
    if child is None:
        raise LookupError("Không tìm thấy hồ sơ trẻ hoặc bạn không có quyền truy cập")

    child_repository.update_child_timezone(
        child,
        timezone_name=data.timezone_name,
    )
    db.flush()
    return child
