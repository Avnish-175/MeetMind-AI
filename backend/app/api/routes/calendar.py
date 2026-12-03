from datetime import datetime

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.database.dependencies import get_db
from app.models.user import User
from app.schemas.calendar_event import (
    CalendarEventCreate,
    CalendarEventListResponse,
    CalendarEventResponse,
    CalendarEventUpdate,
    EventSourceType,
    EventType,
)
from app.services.calendar_service import (
    _check_overlap,
    _to_event_response,
    create_calendar_event,
    delete_calendar_event,
    get_calendar_event_by_id,
    list_calendar_events,
    update_calendar_event,
)

router = APIRouter(prefix="/api/v1/calendar", tags=["Calendar"])


@router.post(
    "/events",
    response_model=CalendarEventResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_event(
    payload: CalendarEventCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CalendarEventResponse:
    """Create a calendar event for the authenticated user."""
    return create_calendar_event(db=db, user_id=current_user.id, payload=payload)


@router.get(
    "/events",
    response_model=CalendarEventListResponse,
    status_code=status.HTTP_200_OK,
)
def get_events(
    start_from: datetime | None = Query(default=None),
    end_to: datetime | None = Query(default=None),
    event_type: EventType | None = Query(default=None),
    source_type: EventSourceType | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CalendarEventListResponse:
    """List calendar events for the authenticated user with optional date-range filtering."""
    items = list_calendar_events(
        db=db,
        user_id=current_user.id,
        start_from=start_from,
        end_to=end_to,
        event_type=event_type,
        source_type=source_type,
    )
    return CalendarEventListResponse(items=items, total=len(items))


@router.get(
    "/events/{event_id}",
    response_model=CalendarEventResponse,
    status_code=status.HTTP_200_OK,
)
def get_event_detail(
    event_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CalendarEventResponse:
    """Retrieve a single calendar event owned by the authenticated user."""
    event = get_calendar_event_by_id(db=db, user_id=current_user.id, event_id=event_id)
    has_overlap = _check_overlap(
        db=db,
        user_id=current_user.id,
        start_dt=event.start_datetime,
        end_dt=event.end_datetime,
        all_day=event.all_day,
        exclude_event_id=event.id,
    )
    return _to_event_response(event, has_overlap=has_overlap)


@router.patch(
    "/events/{event_id}",
    response_model=CalendarEventResponse,
    status_code=status.HTTP_200_OK,
)
def patch_event(
    event_id: int,
    payload: CalendarEventUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CalendarEventResponse:
    """Update a calendar event owned by the authenticated user."""
    return update_calendar_event(
        db=db, user_id=current_user.id, event_id=event_id, payload=payload
    )


@router.delete("/events/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_event(
    event_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a calendar event owned by the authenticated user."""
    delete_calendar_event(db=db, user_id=current_user.id, event_id=event_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
