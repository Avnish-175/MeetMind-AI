from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import asc
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.models.calendar_event import CalendarEvent
from app.models.meeting import Meeting
from app.models.task import Task
from app.schemas.calendar_event import (
    CalendarEventCreate,
    CalendarEventResponse,
    CalendarEventUpdate,
)


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo(settings.APP_TIMEZONE))
    return dt.astimezone(timezone.utc)


def _validate_links(
    db: Session,
    user_id: int,
    meeting_id: int | None,
    task_id: int | None,
) -> None:
    if meeting_id is not None:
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
    if task_id is not None:
        task = (
            db.query(Task)
            .filter(Task.id == task_id, Task.user_id == user_id)
            .first()
        )
        if task is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Referenced task not found.",
            )


def _check_overlap(
    db: Session,
    user_id: int,
    start_dt: datetime,
    end_dt: datetime,
    all_day: bool,
    exclude_event_id: int | None = None,
) -> bool:
    if all_day:
        return False
    query = db.query(CalendarEvent.id).filter(
        CalendarEvent.user_id == user_id,
        CalendarEvent.all_day.is_(False),
        CalendarEvent.start_datetime < end_dt,
        CalendarEvent.end_datetime > start_dt,
    )
    if exclude_event_id is not None:
        query = query.filter(CalendarEvent.id != exclude_event_id)
    return query.first() is not None


def _to_event_response(
    event: CalendarEvent,
    has_overlap: bool = False,
) -> CalendarEventResponse:
    resp = CalendarEventResponse.model_validate(event)
    resp.meeting_title = event.meeting.title if event.meeting is not None else None
    resp.task_title = event.task.title if event.task is not None else None
    resp.has_overlap = has_overlap
    if event.reminder_minutes is not None:
        resp.reminder_at = event.start_datetime - timedelta(minutes=event.reminder_minutes)
    else:
        resp.reminder_at = None
    return resp


def create_calendar_event(
    db: Session,
    user_id: int,
    payload: CalendarEventCreate,
) -> CalendarEventResponse:
    """Create a calendar event for the authenticated user."""
    _validate_links(db, user_id, payload.meeting_id, payload.task_id)

    resolved_source = payload.source_type
    if payload.task_id is not None and resolved_source == "Manual":
        resolved_source = "Task"
    elif payload.meeting_id is not None and resolved_source == "Manual":
        resolved_source = "Meeting"

    start_utc = _to_utc(payload.start_datetime)
    end_utc = _to_utc(payload.end_datetime)

    has_overlap = _check_overlap(
        db,
        user_id,
        start_utc,
        end_utc,
        payload.all_day,
    )

    event = CalendarEvent(
        user_id=user_id,
        title=payload.title,
        description=payload.description,
        start_datetime=start_utc,
        end_datetime=end_utc,
        all_day=payload.all_day,
        location=payload.location,
        event_type=payload.event_type,
        reminder_minutes=payload.reminder_minutes,
        source_type=resolved_source,
        meeting_id=payload.meeting_id,
        task_id=payload.task_id,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    loaded = (
        db.query(CalendarEvent)
        .options(joinedload(CalendarEvent.meeting), joinedload(CalendarEvent.task))
        .filter(CalendarEvent.id == event.id)
        .first()
    )
    return _to_event_response(loaded or event, has_overlap=has_overlap)


def list_calendar_events(
    db: Session,
    user_id: int,
    start_from: datetime | None = None,
    end_to: datetime | None = None,
    event_type: str | None = None,
    source_type: str | None = None,
) -> list[CalendarEventResponse]:
    """List calendar events for a user, optionally filtered by date range and type."""
    query = (
        db.query(CalendarEvent)
        .options(joinedload(CalendarEvent.meeting), joinedload(CalendarEvent.task))
        .filter(CalendarEvent.user_id == user_id)
    )

    if start_from is not None:
        query = query.filter(CalendarEvent.end_datetime >= start_from)
    if end_to is not None:
        query = query.filter(CalendarEvent.start_datetime <= end_to)
    if event_type:
        query = query.filter(CalendarEvent.event_type == event_type)
    if source_type:
        query = query.filter(CalendarEvent.source_type == source_type)

    events = query.order_by(asc(CalendarEvent.start_datetime), asc(CalendarEvent.id)).all()

    # Compute pairwise overlaps among timed events in the returned slice
    timed = [e for e in events if not e.all_day]
    overlap_ids: set[int] = set()
    for idx, ev in enumerate(timed):
        for other in timed[idx + 1 :]:
            if other.start_datetime < ev.end_datetime and other.end_datetime > ev.start_datetime:
                overlap_ids.add(ev.id)
                overlap_ids.add(other.id)

    return [_to_event_response(ev, has_overlap=(ev.id in overlap_ids)) for ev in events]


def get_calendar_event_by_id(
    db: Session,
    user_id: int,
    event_id: int,
) -> CalendarEvent:
    """Fetch a user-owned calendar event or raise 404."""
    event = (
        db.query(CalendarEvent)
        .options(joinedload(CalendarEvent.meeting), joinedload(CalendarEvent.task))
        .filter(CalendarEvent.id == event_id, CalendarEvent.user_id == user_id)
        .first()
    )
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Calendar event not found.",
        )
    return event


def update_calendar_event(
    db: Session,
    user_id: int,
    event_id: int,
    payload: CalendarEventUpdate,
) -> CalendarEventResponse:
    """Update a user-owned calendar event, validating start/end datetime ordering."""
    event = get_calendar_event_by_id(db, user_id, event_id)

    new_start = _to_utc(payload.start_datetime) if payload.start_datetime is not None else event.start_datetime
    new_end = _to_utc(payload.end_datetime) if payload.end_datetime is not None else event.end_datetime
    if new_end <= new_start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="end_datetime must be later than start_datetime.",
        )

    if payload.title is not None:
        event.title = payload.title
    if payload.description is not None:
        event.description = payload.description
    event.start_datetime = new_start
    event.end_datetime = new_end
    if payload.all_day is not None:
        event.all_day = payload.all_day
    if payload.location is not None:
        event.location = payload.location
    if payload.event_type is not None:
        event.event_type = payload.event_type
    if payload.clear_reminder:
        event.reminder_minutes = None
    elif payload.reminder_minutes is not None:
        event.reminder_minutes = payload.reminder_minutes

    has_overlap = _check_overlap(
        db,
        user_id,
        event.start_datetime,
        event.end_datetime,
        event.all_day,
        exclude_event_id=event.id,
    )

    db.commit()
    db.refresh(event)
    return _to_event_response(
        get_calendar_event_by_id(db, user_id, event_id),
        has_overlap=has_overlap,
    )


def delete_calendar_event(db: Session, user_id: int, event_id: int) -> None:
    """Delete a user-owned calendar event."""
    event = get_calendar_event_by_id(db, user_id, event_id)
    db.delete(event)
    db.commit()


def get_upcoming_events_for_assistant(
    db: Session,
    user_id: int,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Controlled, user-scoped upcoming calendar events for AI Assistant context."""
    now = datetime.now(timezone.utc)
    events = (
        db.query(CalendarEvent)
        .options(joinedload(CalendarEvent.meeting), joinedload(CalendarEvent.task))
        .filter(
            CalendarEvent.user_id == user_id,
            CalendarEvent.end_datetime >= now,
        )
        .order_by(asc(CalendarEvent.start_datetime))
        .limit(limit)
        .all()
    )
    return [
        {
            "id": ev.id,
            "title": ev.title,
            "start_datetime": ev.start_datetime.isoformat(),
            "end_datetime": ev.end_datetime.isoformat(),
            "all_day": ev.all_day,
            "event_type": ev.event_type,
            "location": ev.location,
            "reminder_minutes": ev.reminder_minutes,
            "meeting_title": ev.meeting.title if ev.meeting else None,
            "task_title": ev.task.title if ev.task else None,
        }
        for ev in events
    ]
