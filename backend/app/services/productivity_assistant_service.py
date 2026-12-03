import json
from typing import Any

from sqlalchemy.orm import Session

from app.services.calendar_service import get_upcoming_events_for_assistant
from app.services.note_service import search_notes_for_assistant
from app.services.task_service import get_tasks_summary_for_assistant

_PRODUCTIVITY_KEYWORDS = (
    "task",
    "tasks",
    "todo",
    "overdue",
    "deadline",
    "deadlines",
    "calendar",
    "event",
    "events",
    "schedule",
    "upcoming",
    "reminder",
    "reminders",
    "note",
    "notes",
    "pinned",
    "meeting notes",
    "productivity",
)


def is_productivity_query(query_text: str) -> bool:
    """Detect whether a user message references tasks, calendar events, or notes."""
    lowered = query_text.lower()
    return any(kw in lowered for kw in _PRODUCTIVITY_KEYWORDS)


def get_productivity_tools_snapshot(
    db: Session,
    user_id: int,
    query_text: str,
    meeting_id: int | None = None,
) -> dict[str, Any]:
    """Gather controlled, read-only, user-scoped productivity context for the AI assistant."""
    lowered = query_text.lower()
    overdue_only = "overdue" in lowered

    tasks = get_tasks_summary_for_assistant(
        db=db,
        user_id=user_id,
        overdue_only=overdue_only,
        limit=10,
    )
    overdue_tasks = (
        tasks
        if overdue_only
        else get_tasks_summary_for_assistant(
            db=db,
            user_id=user_id,
            overdue_only=True,
            limit=5,
        )
    )
    upcoming_events = get_upcoming_events_for_assistant(
        db=db,
        user_id=user_id,
        limit=10,
    )

    # Search notes matching keywords or linked to a meeting; fall back to recent notes
    notes = search_notes_for_assistant(
        db=db,
        user_id=user_id,
        query_text=None,
        meeting_id=meeting_id,
        limit=6,
    )

    return {
        "tasks": tasks,
        "overdue_tasks": overdue_tasks,
        "upcoming_calendar_events": upcoming_events,
        "notes": notes,
    }


def build_productivity_system_prompt(
    base_prompt: str,
    db: Session,
    user_id: int,
    query_text: str,
) -> str:
    """Append read-only user productivity context to the system prompt when relevant."""
    if not is_productivity_query(query_text):
        return base_prompt

    snapshot = get_productivity_tools_snapshot(db=db, user_id=user_id, query_text=query_text)
    serialized = json.dumps(snapshot, indent=2)
    return (
        f"{base_prompt}\n\n"
        "USER PRODUCTIVITY CONTEXT (Read-Only, Scoped to Authenticated User):\n"
        "Use this structured data to answer questions about the user's tasks, overdue items, "
        "upcoming calendar events, and smart notes. Do not invent items not present below, and "
        "note that you cannot directly modify tasks, events, or notes without user action.\n"
        f"{serialized}"
    )
