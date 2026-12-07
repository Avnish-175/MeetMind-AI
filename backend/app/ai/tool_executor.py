from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.tool_registry import TOOL_REGISTRY
from app.core.config import settings
from app.models.meeting import Meeting
from app.models.meeting_analysis import MeetingAnalysis
from app.models.pending_agent_action import PendingAgentAction
from app.schemas.calendar_event import CalendarEventCreate, CalendarEventUpdate
from app.schemas.note import NoteCreate, NoteUpdate
from app.schemas.task import TaskCreate, TaskUpdate
from app.services.calendar_service import (
    create_calendar_event,
    get_upcoming_events_for_assistant,
    list_calendar_events,
    update_calendar_event,
)
from app.services.note_service import (
    create_note,
    get_note_by_id,
    list_notes,
    update_note,
)
from app.services.rag_service import answer_meeting_question
from app.services.task_service import (
    create_task,
    get_task_by_id,
    list_tasks,
    update_task,
)


def _parse_iso_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(f"Invalid or ambiguous datetime '{value}'. Use ISO-8601 format.") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo(settings.APP_TIMEZONE))
    return dt.astimezone(timezone.utc)


def _build_action_summary(tool_name: str, args: dict[str, Any]) -> str:
    if tool_name == "create_task":
        return f"Create task: {args.get('title', '')}"
    if tool_name == "update_task_status":
        return f"Update task #{args.get('task_id')} status to {args.get('status')}"
    if tool_name == "create_calendar_event":
        return f"Schedule event: {args.get('title', '')} ({args.get('start_datetime', '')})"
    if tool_name == "update_calendar_event":
        return f"Update calendar event #{args.get('event_id')}"
    if tool_name == "create_note":
        return f"Create {args.get('note_type', 'Personal')} note: {args.get('title', '')}"
    if tool_name == "update_note":
        return f"Update note #{args.get('note_id')}"
    return f"Execute {tool_name}"


async def execute_read_tool(
    db: Session,
    user_id: int,
    tool_name: str,
    raw_args: dict[str, Any],
) -> tuple[bool, str, Any]:
    """Validate arguments and execute a read-only tool scoped to `user_id`."""
    tool = TOOL_REGISTRY.get(tool_name)
    if tool is None or tool.is_write:
        return False, f"Unknown or non-read tool: {tool_name}", None

    try:
        args = tool.args_schema.model_validate(raw_args)
    except ValidationError as exc:
        return False, f"Invalid arguments for {tool_name}: {exc}", None

    try:
        if tool_name == "search_meetings":
            q = db.query(Meeting).filter(Meeting.user_id == user_id)
            if args.query.strip():
                pattern = f"%{args.query.strip()}%"
                q = q.filter(Meeting.title.ilike(pattern) | Meeting.description.ilike(pattern))
            meetings = (
                q.order_by(Meeting.created_at.desc(), Meeting.id.desc())
                .limit(args.limit)
                .all()
            )
            data = [
                {
                    "id": m.id,
                    "title": m.title,
                    "processing_status": m.processing_status,
                    "embedding_status": m.embedding_status,
                    "created_at": m.created_at.isoformat(),
                }
                for m in meetings
            ]
            return True, f"Found {len(data)} meeting(s).", data

        if tool_name in ("get_meeting_summary", "get_meeting_decisions", "get_meeting_action_items"):
            meeting = (
                db.query(Meeting)
                .filter(Meeting.id == args.meeting_id, Meeting.user_id == user_id)
                .first()
            )
            if meeting is None:
                return False, "Meeting not found.", None
            analysis = (
                db.query(MeetingAnalysis)
                .filter(MeetingAnalysis.meeting_id == meeting.id)
                .first()
            )
            if analysis is None or analysis.status != "completed":
                return False, "Meeting analysis is not completed yet.", None
            if tool_name == "get_meeting_summary":
                return True, f"Retrieved summary for '{meeting.title}'.", {
                    "meeting_id": meeting.id,
                    "meeting_title": meeting.title,
                    "summary": analysis.summary,
                }
            if tool_name == "get_meeting_decisions":
                return True, f"Retrieved {len(analysis.decisions or [])} decision(s).", {
                    "meeting_id": meeting.id,
                    "decisions": analysis.decisions or [],
                }
            return True, f"Retrieved {len(analysis.action_items or [])} action item(s).", {
                "meeting_id": meeting.id,
                "action_items": analysis.action_items or [],
            }

        if tool_name == "search_meeting_transcripts":
            rag = await answer_meeting_question(
                db=db,
                user_id=user_id,
                question=args.question,
                meeting_id=args.meeting_id,
            )
            return True, "Searched meeting transcripts via RAG.", rag

        if tool_name == "list_tasks":
            items, total, counts = list_tasks(
                db=db,
                user_id=user_id,
                status_filter=args.status,
                priority_filter=args.priority,
                overdue_only=args.overdue_only,
                limit=args.limit,
            )
            return True, f"Retrieved {len(items)} of {total} task(s).", {
                "counts": counts.model_dump(),
                "items": [t.model_dump(mode="json") for t in items],
            }

        if tool_name == "search_tasks":
            items, total, _ = list_tasks(
                db=db,
                user_id=user_id,
                search=args.query,
                limit=args.limit,
            )
            return True, f"Found {total} matching task(s).", [
                t.model_dump(mode="json") for t in items
            ]

        if tool_name == "get_task_details":
            task = get_task_by_id(db=db, user_id=user_id, task_id=args.task_id)
            return True, f"Retrieved task #{task.id}.", {
                "id": task.id,
                "title": task.title,
                "description": task.description,
                "status": task.status,
                "priority": task.priority,
                "due_date": task.due_date.isoformat() if task.due_date else None,
                "subtasks": [
                    {"id": s.id, "title": s.title, "is_completed": s.is_completed}
                    for s in task.subtasks
                ],
            }

        if tool_name == "get_overdue_tasks":
            items, total, _ = list_tasks(
                db=db,
                user_id=user_id,
                overdue_only=True,
                sort_by="due_date",
                sort_order="asc",
                limit=args.limit,
            )
            return True, f"Found {total} overdue task(s).", [
                t.model_dump(mode="json") for t in items
            ]

        if tool_name == "get_upcoming_events":
            events = get_upcoming_events_for_assistant(
                db=db, user_id=user_id, limit=args.limit
            )
            return True, f"Retrieved {len(events)} upcoming event(s).", events

        if tool_name == "search_calendar_events":
            events = list_calendar_events(
                db=db,
                user_id=user_id,
                start_from=_parse_iso_dt(args.start_from),
                end_to=_parse_iso_dt(args.end_to),
                event_type=args.event_type,
            )
            return True, f"Found {len(events)} calendar event(s).", [
                e.model_dump(mode="json") for e in events
            ]

        if tool_name == "check_calendar_conflicts":
            start_dt = _parse_iso_dt(args.start_datetime)
            end_dt = _parse_iso_dt(args.end_datetime)
            if start_dt is None or end_dt is None or end_dt <= start_dt:
                return False, "Invalid start_datetime / end_datetime range.", None
            events = list_calendar_events(
                db=db,
                user_id=user_id,
                start_from=start_dt,
                end_to=end_dt,
            )
            return True, f"Found {len(events)} conflicting event(s).", [
                e.model_dump(mode="json") for e in events
            ]

        if tool_name == "search_notes":
            notes, total = list_notes(
                db=db,
                user_id=user_id,
                note_type=args.note_type,
                meeting_id=args.meeting_id,
                search=args.query or None,
                limit=args.limit,
            )
            return True, f"Found {total} note(s).", [
                n.model_dump(mode="json") for n in notes
            ]

        if tool_name == "get_note_content":
            note = get_note_by_id(db=db, user_id=user_id, note_id=args.note_id)
            return True, f"Retrieved note #{note.id}.", {
                "id": note.id,
                "title": note.title,
                "content": note.content,
                "note_type": note.note_type,
                "is_pinned": note.is_pinned,
            }

        return False, f"Unhandled read tool: {tool_name}", None
    except HTTPException as exc:
        return False, str(exc.detail), None
    except Exception as exc:
        return False, f"Tool execution error: {exc}", None


def stage_write_tool(
    db: Session,
    user_id: int,
    conversation_id: int | None,
    tool_name: str,
    raw_args: dict[str, Any],
) -> tuple[bool, str, PendingAgentAction | None]:
    """Validate a write tool's arguments and persist a PendingAgentAction for user approval."""
    tool = TOOL_REGISTRY.get(tool_name)
    if tool is None or not tool.is_write:
        return False, f"Unknown or non-write tool: {tool_name}", None

    normalized_args = dict(raw_args)
    if tool_name == "create_task":
        if normalized_args.get("meeting_id") in ("", None):
            normalized_args["meeting_id"] = None
        if normalized_args.get("priority") in (None, "", "Todo"):
            normalized_args["priority"] = "Medium"

    try:
        validated = tool.args_schema.model_validate(normalized_args)
    except ValidationError as exc:
        return False, f"Invalid arguments for {tool_name}: {exc}", None

    args_dict = validated.model_dump(mode="json")

    # Validate datetime fields early so invalid/ambiguous dates are never staged
    try:
        if tool_name == "create_task" and args_dict.get("due_date"):
            _parse_iso_dt(args_dict["due_date"])
        elif tool_name == "create_calendar_event":
            s_dt = _parse_iso_dt(args_dict.get("start_datetime"))
            e_dt = _parse_iso_dt(args_dict.get("end_datetime"))
            if s_dt is None or e_dt is None or e_dt <= s_dt:
                return False, "end_datetime must be later than start_datetime.", None
        elif tool_name == "update_calendar_event":
            s_dt = _parse_iso_dt(args_dict.get("start_datetime"))
            e_dt = _parse_iso_dt(args_dict.get("end_datetime"))
            if s_dt is not None and e_dt is not None and e_dt <= s_dt:
                return False, "end_datetime must be later than start_datetime.", None
    except ValueError as exc:
        return False, str(exc), None

    summary = _build_action_summary(tool_name, args_dict)

    pending = PendingAgentAction(
        user_id=user_id,
        conversation_id=conversation_id,
        tool_name=tool_name,
        action_summary=summary,
        arguments=args_dict,
        approval_status="pending",
        execution_status="not_executed",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
    )
    db.add(pending)
    db.commit()
    db.refresh(pending)
    return True, summary, pending


def approve_and_execute_pending_action(
    db: Session,
    user_id: int,
    action_id: int,
) -> PendingAgentAction:
    """Atomically approve and execute a pending write action once, enforcing ownership and expiry."""
    stmt = (
        select(PendingAgentAction)
        .where(
            PendingAgentAction.id == action_id,
            PendingAgentAction.user_id == user_id,
        )
        .with_for_update()
    )
    action = db.scalar(stmt)
    if action is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pending action not found.",
        )

    if action.execution_status == "executed" or action.approval_status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Action already {action.approval_status} ({action.execution_status}).",
        )

    now = datetime.now(timezone.utc)
    expires_at = action.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < now:
        action.approval_status = "expired"
        db.commit()
        db.refresh(action)
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Pending action has expired.",
        )

    action.approval_status = "approved"
    action.approved_at = now

    try:
        args = action.arguments
        result_data: dict[str, Any] = {}

        if action.tool_name == "create_task":
            payload = TaskCreate(
                title=args["title"],
                description=args.get("description"),
                priority=args.get("priority", "Medium"),
                status=args.get("status", "Todo"),
                due_date=_parse_iso_dt(args.get("due_date")),
                source_type="Meeting" if args.get("meeting_id") else "Manual",
                meeting_id=args.get("meeting_id"),
            )
            created = create_task(db=db, user_id=user_id, payload=payload)
            result_data = created.model_dump(mode="json")

        elif action.tool_name == "update_task_status":
            updated = update_task(
                db=db,
                user_id=user_id,
                task_id=int(args["task_id"]),
                payload=TaskUpdate(status=args["status"]),
            )
            result_data = updated.model_dump(mode="json")

        elif action.tool_name == "create_calendar_event":
            start_dt = _parse_iso_dt(args["start_datetime"])
            end_dt = _parse_iso_dt(args["end_datetime"])
            if start_dt is None or end_dt is None:
                raise ValueError("start_datetime and end_datetime are required.")
            payload = CalendarEventCreate(
                title=args["title"],
                description=args.get("description"),
                start_datetime=start_dt,
                end_datetime=end_dt,
                all_day=bool(args.get("all_day", False)),
                location=args.get("location"),
                event_type=args.get("event_type", "General"),
                reminder_minutes=args.get("reminder_minutes"),
                meeting_id=args.get("meeting_id"),
                task_id=args.get("task_id"),
            )
            created = create_calendar_event(db=db, user_id=user_id, payload=payload)
            result_data = created.model_dump(mode="json")

        elif action.tool_name == "update_calendar_event":
            updated = update_calendar_event(
                db=db,
                user_id=user_id,
                event_id=int(args["event_id"]),
                payload=CalendarEventUpdate(
                    title=args.get("title"),
                    description=args.get("description"),
                    start_datetime=_parse_iso_dt(args.get("start_datetime")),
                    end_datetime=_parse_iso_dt(args.get("end_datetime")),
                    location=args.get("location"),
                    reminder_minutes=args.get("reminder_minutes"),
                ),
            )
            result_data = updated.model_dump(mode="json")

        elif action.tool_name == "create_note":
            payload = NoteCreate(
                title=args["title"],
                content=args.get("content", ""),
                note_type=args.get("note_type", "Personal"),
                meeting_id=args.get("meeting_id"),
                is_pinned=bool(args.get("is_pinned", False)),
            )
            created = create_note(db=db, user_id=user_id, payload=payload)
            result_data = created.model_dump(mode="json")

        elif action.tool_name == "update_note":
            updated = update_note(
                db=db,
                user_id=user_id,
                note_id=int(args["note_id"]),
                payload=NoteUpdate(
                    title=args.get("title"),
                    content=args.get("content"),
                    is_pinned=args.get("is_pinned"),
                ),
            )
            result_data = updated.model_dump(mode="json")

        else:
            raise ValueError(f"Unsupported write tool: {action.tool_name}")

        action.execution_status = "executed"
        action.execution_result = result_data
        action.executed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(action)
        return action

    except HTTPException as exc:
        action.execution_status = "failed"
        action.error_message = str(exc.detail)
        db.commit()
        db.refresh(action)
        raise
    except Exception as exc:
        action.execution_status = "failed"
        action.error_message = str(exc)
        db.commit()
        db.refresh(action)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to execute action: {exc}",
        ) from exc


def reject_pending_action(
    db: Session,
    user_id: int,
    action_id: int,
) -> PendingAgentAction:
    """Reject a pending write action owned by `user_id`."""
    stmt = (
        select(PendingAgentAction)
        .where(
            PendingAgentAction.id == action_id,
            PendingAgentAction.user_id == user_id,
        )
        .with_for_update()
    )
    action = db.scalar(stmt)
    if action is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pending action not found.",
        )
    if action.approval_status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Action is already {action.approval_status}.",
        )
    action.approval_status = "rejected"
    db.commit()
    db.refresh(action)
    return action
