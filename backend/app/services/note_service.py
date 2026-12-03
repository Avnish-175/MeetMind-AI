from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session, joinedload

from app.models.meeting import Meeting
from app.models.note import Note
from app.schemas.note import NoteCreate, NoteResponse, NoteUpdate


def _validate_meeting_ownership(db: Session, user_id: int, meeting_id: int | None) -> None:
    if meeting_id is None:
        return
    meeting = (
        db.query(Meeting)
        .filter(Meeting.id == meeting_id, Meeting.user_id == user_id)
        .first()
    )
    if meeting is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Referenced meeting not found.",
        )


def _to_note_response(note: Note) -> NoteResponse:
    resp = NoteResponse.model_validate(note)
    resp.meeting_title = note.meeting.title if note.meeting is not None else None
    return resp


def create_note(db: Session, user_id: int, payload: NoteCreate) -> NoteResponse:
    """Create a personal or meeting-linked smart note."""
    _validate_meeting_ownership(db, user_id, payload.meeting_id)
    resolved_type = "Meeting" if payload.meeting_id is not None else payload.note_type

    note = Note(
        user_id=user_id,
        title=payload.title,
        content=payload.content,
        note_type=resolved_type,
        meeting_id=payload.meeting_id,
        is_pinned=payload.is_pinned,
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    loaded = (
        db.query(Note)
        .options(joinedload(Note.meeting))
        .filter(Note.id == note.id)
        .first()
    )
    return _to_note_response(loaded or note)


def list_notes(
    db: Session,
    user_id: int,
    note_type: str | None = None,
    meeting_id: int | None = None,
    pinned_only: bool = False,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[NoteResponse], int]:
    """List user notes with search, filtering, and pinned-first ordering."""
    query = (
        db.query(Note)
        .options(joinedload(Note.meeting))
        .filter(Note.user_id == user_id)
    )

    if note_type:
        query = query.filter(Note.note_type == note_type)
    if meeting_id is not None:
        query = query.filter(Note.meeting_id == meeting_id)
    if pinned_only:
        query = query.filter(Note.is_pinned.is_(True))
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(Note.title.ilike(pattern), Note.content.ilike(pattern))
        )

    total = query.count()
    items = (
        query.order_by(desc(Note.is_pinned), desc(Note.updated_at), desc(Note.id))
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [_to_note_response(n) for n in items], total


def get_note_by_id(db: Session, user_id: int, note_id: int) -> Note:
    """Fetch a user-owned note or raise 404."""
    note = (
        db.query(Note)
        .options(joinedload(Note.meeting))
        .filter(Note.id == note_id, Note.user_id == user_id)
        .first()
    )
    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found.",
        )
    return note


def update_note(db: Session, user_id: int, note_id: int, payload: NoteUpdate) -> NoteResponse:
    """Update a user-owned note (including pin/unpin)."""
    note = get_note_by_id(db, user_id, note_id)
    if payload.title is not None:
        note.title = payload.title
    if payload.content is not None:
        note.content = payload.content
    if payload.note_type is not None:
        note.note_type = payload.note_type
    if payload.is_pinned is not None:
        note.is_pinned = payload.is_pinned

    db.commit()
    db.refresh(note)
    return _to_note_response(get_note_by_id(db, user_id, note_id))


def delete_note(db: Session, user_id: int, note_id: int) -> None:
    """Delete a user-owned note."""
    note = get_note_by_id(db, user_id, note_id)
    db.delete(note)
    db.commit()


def search_notes_for_assistant(
    db: Session,
    user_id: int,
    query_text: str | None = None,
    meeting_id: int | None = None,
    limit: int = 8,
) -> list[dict[str, Any]]:
    """Controlled, user-scoped note search for AI Assistant context."""
    items, _ = list_notes(
        db=db,
        user_id=user_id,
        meeting_id=meeting_id,
        search=query_text,
        limit=limit,
        offset=0,
    )
    return [
        {
            "id": n.id,
            "title": n.title,
            "note_type": n.note_type,
            "is_pinned": n.is_pinned,
            "meeting_title": n.meeting_title,
            "content_excerpt": (n.content[:300] + "...") if len(n.content) > 300 else n.content,
            "updated_at": n.updated_at.isoformat(),
        }
        for n in items
    ]
