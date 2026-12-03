from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.database.dependencies import get_db
from app.models.user import User
from app.schemas.note import (
    NoteCreate,
    NoteListResponse,
    NoteResponse,
    NoteType,
    NoteUpdate,
)
from app.services.note_service import (
    _to_note_response,
    create_note,
    delete_note,
    get_note_by_id,
    list_notes,
    update_note,
)

router = APIRouter(prefix="/api/v1/notes", tags=["Notes"])


@router.post("", response_model=NoteResponse, status_code=status.HTTP_201_CREATED)
def create_new_note(
    payload: NoteCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NoteResponse:
    """Create a personal or meeting-linked smart note."""
    return create_note(db=db, user_id=current_user.id, payload=payload)


@router.get("", response_model=NoteListResponse, status_code=status.HTTP_200_OK)
def get_notes(
    note_type: NoteType | None = Query(default=None),
    meeting_id: int | None = Query(default=None, ge=1),
    pinned_only: bool = Query(default=False),
    search: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NoteListResponse:
    """List smart notes for the authenticated user with search and filtering."""
    items, total = list_notes(
        db=db,
        user_id=current_user.id,
        note_type=note_type,
        meeting_id=meeting_id,
        pinned_only=pinned_only,
        search=search,
        limit=limit,
        offset=offset,
    )
    return NoteListResponse(items=items, total=total)


@router.get("/{note_id}", response_model=NoteResponse, status_code=status.HTTP_200_OK)
def get_note_detail(
    note_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NoteResponse:
    """Retrieve a single smart note owned by the authenticated user."""
    note = get_note_by_id(db=db, user_id=current_user.id, note_id=note_id)
    return _to_note_response(note)


@router.patch("/{note_id}", response_model=NoteResponse, status_code=status.HTTP_200_OK)
def patch_note(
    note_id: int,
    payload: NoteUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NoteResponse:
    """Update or pin/unpin a smart note owned by the authenticated user."""
    return update_note(db=db, user_id=current_user.id, note_id=note_id, payload=payload)


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_note(
    note_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a smart note owned by the authenticated user."""
    delete_note(db=db, user_id=current_user.id, note_id=note_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
