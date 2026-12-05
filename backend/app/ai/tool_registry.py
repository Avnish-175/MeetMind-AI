from dataclasses import dataclass
from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, Field


def _validate_strict_positive_int(value: Any) -> int:
    """Reject booleans, strings, placeholders, floats, and null for integer IDs."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(
            "Expected a positive integer ID (not a string, boolean, float, or placeholder)."
        )
    if value < 1:
        raise ValueError("ID must be a positive integer >= 1.")
    return value


def _validate_optional_strict_positive_int(value: Any) -> int | None:
    """Allow None, or a strict positive integer ID."""
    if value is None:
        return None
    return _validate_strict_positive_int(value)


StrictPositiveInt = Annotated[int, BeforeValidator(_validate_strict_positive_int)]
OptionalStrictPositiveInt = Annotated[
    int | None, BeforeValidator(_validate_optional_strict_positive_int)
]


# --- Meeting Tool Arguments ---
class SearchMeetingsArgs(BaseModel):
    query: str = Field(default="", description="Search text for meeting title or description")
    limit: int = Field(default=10, ge=1, le=25)


class MeetingIdArgs(BaseModel):
    meeting_id: StrictPositiveInt = Field(..., description="Positive integer ID of the user-owned meeting")


class SearchMeetingTranscriptsArgs(BaseModel):
    question: str = Field(..., min_length=1, description="Question or topic to search in transcripts")
    meeting_id: OptionalStrictPositiveInt = Field(default=None, description="Optional positive integer meeting ID")


# --- Task Tool Arguments ---
class ListTasksArgs(BaseModel):
    status: Literal["Todo", "In Progress", "Completed"] | None = None
    priority: Literal["Low", "Medium", "High", "Urgent"] | None = None
    overdue_only: bool = False
    limit: int = Field(default=15, ge=1, le=50)


class SearchTasksArgs(BaseModel):
    query: str = Field(..., min_length=1, description="Search query for task title or description")
    limit: int = Field(default=15, ge=1, le=50)


class TaskIdArgs(BaseModel):
    task_id: int = Field(..., ge=1, description="ID of the user-owned task")


class OverdueTasksArgs(BaseModel):
    limit: int = Field(default=15, ge=1, le=50)


class CreateTaskArgs(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    priority: Literal["Low", "Medium", "High", "Urgent"] = "Medium"
    status: Literal["Todo", "In Progress", "Completed"] = "Todo"
    due_date: str | None = Field(default=None, description="ISO-8601 datetime string or null")
    meeting_id: OptionalStrictPositiveInt = Field(default=None)


class UpdateTaskStatusArgs(BaseModel):
    task_id: int = Field(..., ge=1)
    status: Literal["Todo", "In Progress", "Completed"]


# --- Calendar Tool Arguments ---
class UpcomingEventsArgs(BaseModel):
    limit: int = Field(default=10, ge=1, le=30)


class SearchCalendarEventsArgs(BaseModel):
    start_from: str | None = Field(default=None, description="ISO-8601 start datetime")
    end_to: str | None = Field(default=None, description="ISO-8601 end datetime")
    event_type: Literal["General", "Meeting", "Task", "Reminder", "Personal", "Deadline"] | None = None


class CheckCalendarConflictsArgs(BaseModel):
    start_datetime: str = Field(..., description="ISO-8601 start datetime")
    end_datetime: str = Field(..., description="ISO-8601 end datetime")


class CreateCalendarEventArgs(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    start_datetime: str = Field(..., description="ISO-8601 start datetime")
    end_datetime: str = Field(..., description="ISO-8601 end datetime")
    all_day: bool = False
    location: str | None = None
    event_type: Literal["General", "Meeting", "Task", "Reminder", "Personal", "Deadline"] = "General"
    reminder_minutes: int | None = Field(default=15, ge=0, le=43200)
    meeting_id: OptionalStrictPositiveInt = Field(default=None)
    task_id: int | None = Field(default=None, ge=1)


class UpdateCalendarEventArgs(BaseModel):
    event_id: int = Field(..., ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    start_datetime: str | None = None
    end_datetime: str | None = None
    location: str | None = None
    reminder_minutes: int | None = Field(default=None, ge=0, le=43200)


# --- Notes Tool Arguments ---
class SearchNotesArgs(BaseModel):
    query: str = Field(default="", description="Search text for note title or content")
    note_type: Literal["Personal", "Meeting"] | None = None
    meeting_id: OptionalStrictPositiveInt = Field(default=None)
    limit: int = Field(default=10, ge=1, le=30)


class NoteIdArgs(BaseModel):
    note_id: int = Field(..., ge=1)


class CreateNoteArgs(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    content: str = Field(default="")
    note_type: Literal["Personal", "Meeting"] = "Personal"
    meeting_id: OptionalStrictPositiveInt = Field(default=None)
    is_pinned: bool = False


class UpdateNoteArgs(BaseModel):
    note_id: int = Field(..., ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=255)
    content: str | None = None
    is_pinned: bool | None = None


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    is_write: bool
    args_schema: type[BaseModel]


TOOL_REGISTRY: dict[str, ToolDefinition] = {
    # Meetings
    "search_meetings": ToolDefinition(
        name="search_meetings",
        description="Search user meetings by title or description.",
        is_write=False,
        args_schema=SearchMeetingsArgs,
    ),
    "get_meeting_summary": ToolDefinition(
        name="get_meeting_summary",
        description="Retrieve the AI summary for a specific meeting_id.",
        is_write=False,
        args_schema=MeetingIdArgs,
    ),
    "get_meeting_decisions": ToolDefinition(
        name="get_meeting_decisions",
        description="Retrieve extracted decisions for a specific meeting_id.",
        is_write=False,
        args_schema=MeetingIdArgs,
    ),
    "get_meeting_action_items": ToolDefinition(
        name="get_meeting_action_items",
        description="Retrieve extracted action items for a specific meeting_id.",
        is_write=False,
        args_schema=MeetingIdArgs,
    ),
    "search_meeting_transcripts": ToolDefinition(
        name="search_meeting_transcripts",
        description="Search meeting transcripts using local RAG for a question and optional meeting_id.",
        is_write=False,
        args_schema=SearchMeetingTranscriptsArgs,
    ),
    # Tasks
    "list_tasks": ToolDefinition(
        name="list_tasks",
        description="List tasks filtered by optional status, priority, or overdue_only.",
        is_write=False,
        args_schema=ListTasksArgs,
    ),
    "search_tasks": ToolDefinition(
        name="search_tasks",
        description="Search tasks by title or description.",
        is_write=False,
        args_schema=SearchTasksArgs,
    ),
    "get_task_details": ToolDefinition(
        name="get_task_details",
        description="Retrieve full details and subtasks for a specific task_id.",
        is_write=False,
        args_schema=TaskIdArgs,
    ),
    "get_overdue_tasks": ToolDefinition(
        name="get_overdue_tasks",
        description="Retrieve all incomplete tasks whose due_date has passed.",
        is_write=False,
        args_schema=OverdueTasksArgs,
    ),
    "create_task": ToolDefinition(
        name="create_task",
        description="Create a new task (requires user approval). Args: title, optional description, priority, status, due_date (ISO-8601), meeting_id.",
        is_write=True,
        args_schema=CreateTaskArgs,
    ),
    "update_task_status": ToolDefinition(
        name="update_task_status",
        description="Update a task's status to Todo, In Progress, or Completed (requires user approval).",
        is_write=True,
        args_schema=UpdateTaskStatusArgs,
    ),
    # Calendar
    "get_upcoming_events": ToolDefinition(
        name="get_upcoming_events",
        description="Retrieve upcoming calendar events for the user.",
        is_write=False,
        args_schema=UpcomingEventsArgs,
    ),
    "search_calendar_events": ToolDefinition(
        name="search_calendar_events",
        description="Search calendar events by optional start_from, end_to (ISO-8601), or event_type.",
        is_write=False,
        args_schema=SearchCalendarEventsArgs,
    ),
    "check_calendar_conflicts": ToolDefinition(
        name="check_calendar_conflicts",
        description="Identify overlapping calendar events between start_datetime and end_datetime.",
        is_write=False,
        args_schema=CheckCalendarConflictsArgs,
    ),
    "create_calendar_event": ToolDefinition(
        name="create_calendar_event",
        description="Create a calendar event (requires user approval). Args: title, start_datetime, end_datetime, optional description, all_day, location, event_type, reminder_minutes, meeting_id, task_id.",
        is_write=True,
        args_schema=CreateCalendarEventArgs,
    ),
    "update_calendar_event": ToolDefinition(
        name="update_calendar_event",
        description="Update an existing calendar event (requires user approval).",
        is_write=True,
        args_schema=UpdateCalendarEventArgs,
    ),
    # Notes
    "search_notes": ToolDefinition(
        name="search_notes",
        description="Search smart notes by query, note_type (Personal/Meeting), or meeting_id.",
        is_write=False,
        args_schema=SearchNotesArgs,
    ),
    "get_note_content": ToolDefinition(
        name="get_note_content",
        description="Retrieve full content of a specific note_id.",
        is_write=False,
        args_schema=NoteIdArgs,
    ),
    "create_note": ToolDefinition(
        name="create_note",
        description="Create a smart note (requires user approval). Args: title, content, note_type (Personal/Meeting), optional meeting_id, is_pinned.",
        is_write=True,
        args_schema=CreateNoteArgs,
    ),
    "update_note": ToolDefinition(
        name="update_note",
        description="Update an existing smart note (requires user approval).",
        is_write=True,
        args_schema=UpdateNoteArgs,
    ),
}


def format_tools_for_prompt() -> str:
    """Format all registered tools and their argument schemas for the LLM prompt."""
    lines: list[str] = []
    for tool in TOOL_REGISTRY.values():
        mode = "WRITE (requires approval)" if tool.is_write else "READ"
        fields = list(tool.args_schema.model_fields.keys())
        lines.append(f"- {tool.name} [{mode}] args={fields}: {tool.description}")
    return "\n".join(lines)
