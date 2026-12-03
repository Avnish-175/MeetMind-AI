from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import asc, case, desc, or_
from sqlalchemy.orm import Session, joinedload

from app.models.meeting import Meeting
from app.models.task import Subtask, Task
from app.schemas.task import (
    SubtaskCreate,
    SubtaskUpdate,
    TaskCreate,
    TaskResponse,
    TaskSummaryCounts,
    TaskUpdate,
)


def _validate_meeting_ownership(db: Session, user_id: int, meeting_id: int | None) -> Meeting | None:
    if meeting_id is None:
        return None
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id, Meeting.user_id == user_id).first()
    if meeting is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Referenced meeting not found.",
        )
    return meeting


def _to_task_response(task: Task) -> TaskResponse:
    resp = TaskResponse.model_validate(task)
    resp.meeting_title = task.meeting.title if task.meeting is not None else None
    return resp


def compute_task_counts(db: Session, user_id: int) -> TaskSummaryCounts:
    """Compute status and overdue counts across all tasks belonging to a user."""
    now = datetime.now(timezone.utc)
    rows = db.query(Task.status, Task.due_date).filter(Task.user_id == user_id).all()
    total = len(rows)
    todo = sum(1 for s, _ in rows if s == "Todo")
    in_progress = sum(1 for s, _ in rows if s == "In Progress")
    completed = sum(1 for s, _ in rows if s == "Completed")
    overdue = sum(
        1
        for s, due in rows
        if s != "Completed" and due is not None and due < now
    )
    return TaskSummaryCounts(
        total=total,
        todo=todo,
        in_progress=in_progress,
        completed=completed,
        overdue=overdue,
    )


def create_task(db: Session, user_id: int, payload: TaskCreate) -> TaskResponse:
    """Create a task (and optional subtasks) for the user, preventing duplicate meeting action items."""
    _validate_meeting_ownership(db, user_id, payload.meeting_id)

    if payload.meeting_id is not None and payload.meeting_action_item_id:
        existing = (
            db.query(Task)
            .filter(
                Task.user_id == user_id,
                Task.meeting_id == payload.meeting_id,
                Task.meeting_action_item_id == payload.meeting_action_item_id,
            )
            .first()
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A task has already been created from this action item.",
            )

    task = Task(
        user_id=user_id,
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
        status=payload.status,
        due_date=payload.due_date,
        source_type="Meeting" if payload.meeting_id is not None else payload.source_type,
        meeting_id=payload.meeting_id,
        meeting_action_item_id=payload.meeting_action_item_id,
    )
    for sub in payload.subtasks:
        task.subtasks.append(Subtask(title=sub.title, is_completed=sub.is_completed))

    db.add(task)
    db.commit()
    db.refresh(task)
    # Reload with relationships
    loaded = (
        db.query(Task)
        .options(joinedload(Task.subtasks), joinedload(Task.meeting))
        .filter(Task.id == task.id)
        .first()
    )
    return _to_task_response(loaded or task)


def list_tasks(
    db: Session,
    user_id: int,
    status_filter: str | None = None,
    priority_filter: str | None = None,
    source_type: str | None = None,
    meeting_id: int | None = None,
    overdue_only: bool = False,
    search: str | None = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[TaskResponse], int, TaskSummaryCounts]:
    """List user tasks with filtering, search, sorting, pagination, and summary counts."""
    query = (
        db.query(Task)
        .options(joinedload(Task.subtasks), joinedload(Task.meeting))
        .filter(Task.user_id == user_id)
    )

    if status_filter:
        query = query.filter(Task.status == status_filter)
    if priority_filter:
        query = query.filter(Task.priority == priority_filter)
    if source_type:
        query = query.filter(Task.source_type == source_type)
    if meeting_id is not None:
        query = query.filter(Task.meeting_id == meeting_id)
    if overdue_only:
        now = datetime.now(timezone.utc)
        query = query.filter(
            Task.status != "Completed",
            Task.due_date.is_not(None),
            Task.due_date < now,
        )
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(Task.title.ilike(pattern), Task.description.ilike(pattern))
        )

    total = query.count()

    order_fn = asc if sort_order.lower() == "asc" else desc
    if sort_by == "due_date":
        # Keep nulls last regardless of direction
        null_order = Task.due_date.is_(None).asc()
        query = query.order_by(null_order, order_fn(Task.due_date), desc(Task.created_at))
    elif sort_by == "priority":
        priority_rank = case(
            (Task.priority == "Urgent", 4),
            (Task.priority == "High", 3),
            (Task.priority == "Medium", 2),
            else_=1,
        )
        query = query.order_by(order_fn(priority_rank), desc(Task.created_at))
    else:
        query = query.order_by(order_fn(Task.created_at), order_fn(Task.id))

    items = query.offset(offset).limit(limit).all()
    counts = compute_task_counts(db, user_id)
    return [_to_task_response(item) for item in items], total, counts


def get_task_by_id(db: Session, user_id: int, task_id: int) -> Task:
    """Fetch a user-owned task or raise 404."""
    task = (
        db.query(Task)
        .options(joinedload(Task.subtasks), joinedload(Task.meeting))
        .filter(Task.id == task_id, Task.user_id == user_id)
        .first()
    )
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found.",
        )
    return task


def update_task(db: Session, user_id: int, task_id: int, payload: TaskUpdate) -> TaskResponse:
    """Update a user-owned task."""
    task = get_task_by_id(db, user_id, task_id)
    if payload.title is not None:
        task.title = payload.title
    if payload.description is not None:
        task.description = payload.description
    if payload.priority is not None:
        task.priority = payload.priority
    if payload.status is not None:
        task.status = payload.status
    if payload.clear_due_date:
        task.due_date = None
    elif payload.due_date is not None:
        task.due_date = payload.due_date

    db.commit()
    db.refresh(task)
    return _to_task_response(get_task_by_id(db, user_id, task_id))


def delete_task(db: Session, user_id: int, task_id: int) -> None:
    """Delete a user-owned task."""
    task = get_task_by_id(db, user_id, task_id)
    db.delete(task)
    db.commit()


def create_subtask(
    db: Session, user_id: int, task_id: int, payload: SubtaskCreate
) -> Subtask:
    """Add a subtask to a user-owned task."""
    task = get_task_by_id(db, user_id, task_id)
    subtask = Subtask(
        task_id=task.id,
        title=payload.title,
        is_completed=payload.is_completed,
    )
    db.add(subtask)
    db.commit()
    db.refresh(subtask)
    return subtask


def update_subtask(
    db: Session,
    user_id: int,
    task_id: int,
    subtask_id: int,
    payload: SubtaskUpdate,
) -> Subtask:
    """Update a subtask belonging to a user-owned task."""
    get_task_by_id(db, user_id, task_id)
    subtask = (
        db.query(Subtask)
        .filter(Subtask.id == subtask_id, Subtask.task_id == task_id)
        .first()
    )
    if subtask is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subtask not found.",
        )
    if payload.title is not None:
        subtask.title = payload.title
    if payload.is_completed is not None:
        subtask.is_completed = payload.is_completed

    db.commit()
    db.refresh(subtask)
    return subtask


def delete_subtask(db: Session, user_id: int, task_id: int, subtask_id: int) -> None:
    """Delete a subtask belonging to a user-owned task."""
    get_task_by_id(db, user_id, task_id)
    subtask = (
        db.query(Subtask)
        .filter(Subtask.id == subtask_id, Subtask.task_id == task_id)
        .first()
    )
    if subtask is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subtask not found.",
        )
    db.delete(subtask)
    db.commit()


def get_tasks_summary_for_assistant(
    db: Session,
    user_id: int,
    overdue_only: bool = False,
    status_filter: str | None = None,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Controlled, user-scoped task summary for AI Assistant context."""
    items, _, _ = list_tasks(
        db=db,
        user_id=user_id,
        status_filter=status_filter,
        overdue_only=overdue_only,
        sort_by="due_date",
        sort_order="asc",
        limit=limit,
        offset=0,
    )
    return [
        {
            "id": t.id,
            "title": t.title,
            "status": t.status,
            "priority": t.priority,
            "due_date": t.due_date.isoformat() if t.due_date else None,
            "source_type": t.source_type,
            "meeting_title": t.meeting_title,
        }
        for t in items
    ]
