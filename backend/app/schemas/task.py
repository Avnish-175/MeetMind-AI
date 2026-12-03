from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

TaskPriority = Literal["Low", "Medium", "High", "Urgent"]
TaskStatus = Literal["Todo", "In Progress", "Completed"]
TaskSourceType = Literal["Manual", "Meeting"]


class SubtaskCreate(BaseModel):
    """Request schema to create a subtask under a task."""

    title: str = Field(..., min_length=1, max_length=255)
    is_completed: bool = False

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Subtask title must not be empty.")
        return stripped


class SubtaskUpdate(BaseModel):
    """Request schema to update a subtask."""

    title: str | None = Field(default=None, min_length=1, max_length=255)
    is_completed: bool | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Subtask title must not be empty.")
        return stripped


class SubtaskResponse(BaseModel):
    """API response schema for a subtask."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    title: str
    is_completed: bool
    created_at: datetime
    updated_at: datetime


class TaskCreate(BaseModel):
    """Request schema to create a manual or meeting-linked task."""

    title: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    priority: TaskPriority = "Medium"
    status: TaskStatus = "Todo"
    due_date: datetime | None = None
    source_type: TaskSourceType = "Manual"
    meeting_id: int | None = None
    meeting_action_item_id: str | None = Field(default=None, max_length=128)
    subtasks: list[SubtaskCreate] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Task title must not be empty.")
        return stripped


class TaskUpdate(BaseModel):
    """Request schema to update an existing task."""

    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    priority: TaskPriority | None = None
    status: TaskStatus | None = None
    due_date: datetime | None = None
    clear_due_date: bool = False

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Task title must not be empty.")
        return stripped


class TaskResponse(BaseModel):
    """API response schema for a task with subtasks and optional source meeting title."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    title: str
    description: str | None
    priority: str
    status: str
    due_date: datetime | None
    source_type: str
    meeting_id: int | None
    meeting_action_item_id: str | None
    meeting_title: str | None = None
    subtasks: list[SubtaskResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class TaskSummaryCounts(BaseModel):
    """Dashboard summary counts for user tasks."""

    total: int
    todo: int
    in_progress: int
    completed: int
    overdue: int


class TaskListResponse(BaseModel):
    """Paginated list response for tasks plus status counts."""

    items: list[TaskResponse]
    total: int
    counts: TaskSummaryCounts
