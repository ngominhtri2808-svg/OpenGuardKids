from datetime import date

from sqlalchemy.orm import Session

from app.models.child import Child


def create_child(
    db: Session,
    *,
    parent_id: str,
    name: str,
    date_of_birth: date | None,
    timezone_name: str,
) -> Child:
    child = Child(
        parent_id=parent_id,
        name=name,
        date_of_birth=date_of_birth,
        timezone_name=timezone_name,
    )
    db.add(child)
    db.flush()
    return child


def list_children_for_parent(db: Session, *, parent_id: str) -> list[Child]:
    return (
        db.query(Child)
        .filter(Child.parent_id == parent_id)
        .order_by(Child.name.asc(), Child.id.asc())
        .all()
    )


def get_child_for_parent(
    db: Session,
    *,
    parent_id: str,
    child_id: str,
) -> Child | None:
    return (
        db.query(Child)
        .filter(Child.id == child_id, Child.parent_id == parent_id)
        .first()
    )


def update_child_timezone(child: Child, *, timezone_name: str) -> Child:
    child.timezone_name = timezone_name
    return child
