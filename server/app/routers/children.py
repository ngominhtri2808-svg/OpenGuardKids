from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.dependencies.auth import get_current_parent
from app.dependencies.database import get_db
from app.models.user import User
from app.schemas.child import ChildCreate, ChildRead, ChildTimezoneUpdate
from app.services import child_service


router = APIRouter(prefix="/children", tags=["Children"])


@router.post(
    "",
    response_model=ChildRead,
    status_code=status.HTTP_201_CREATED,
)
def create_child(
    data: ChildCreate,
    db: Session = Depends(get_db),
    parent: User = Depends(get_current_parent),
):
    return child_service.create_child(db, parent_id=parent.id, data=data)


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
    db: Session = Depends(get_db),
    parent: User = Depends(get_current_parent),
):
    try:
        return child_service.update_child_timezone(
            db,
            parent_id=parent.id,
            child_id=child_id,
            data=data,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
