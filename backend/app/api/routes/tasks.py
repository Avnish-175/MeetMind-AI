from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.database.dependencies import get_db
from app.models.user import User
from app.schemas.task import (
    SubtaskCreate,
    SubtaskResponse,
    SubtaskUpdate,
    TaskCreate,
    TaskListResponse,
    TaskPriority,
    TaskResponse,
    TaskSourceType,
    TaskStatus,
    TaskUpdate,
)
from app.services.task_service import (
    _to_task_response,
    create_subtask,
    create_task,
    delete_subtask,
    delete_task,
    get_task_by_id,
    list_tasks,
    update_subtask,
    update_task,
)

router = APIRouter(prefix="/api/v1/tasks", tags=["Tasks"])


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_new_task(
    payload: TaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskResponse:
    """Create a new task for the authenticated user."""
    return create_task(db=db, user_id=current_user.id, payload=payload)


@router.get("", response_model=TaskListResponse, status_code=status.HTTP_200_OK)
def get_tasks(
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
    priority: TaskPriority | None = Query(default=None),
    source_type: TaskSourceType | None = Query(default=None),
    meeting_id: int | None = Query(default=None, ge=1),
    overdue_only: bool = Query(default=False),
    search: str | None = Query(default=None, max_length=200),
    sort_by: str = Query(default="created_at", pattern="^(created_at|due_date|priority)$"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskListResponse:
    """List tasks for the authenticated user with filtering, search, sorting, and pagination."""
    items, total, counts = list_tasks(
        db=db,
        user_id=current_user.id,
        status_filter=status_filter,
        priority_filter=priority,
        source_type=source_type,
        meeting_id=meeting_id,
        overdue_only=overdue_only,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )
    return TaskListResponse(items=items, total=total, counts=counts)


@router.get("/{task_id}", response_model=TaskResponse, status_code=status.HTTP_200_OK)
def get_task_detail(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskResponse:
    """Retrieve a single task owned by the authenticated user."""
    task = get_task_by_id(db=db, user_id=current_user.id, task_id=task_id)
    return _to_task_response(task)


@router.patch("/{task_id}", response_model=TaskResponse, status_code=status.HTTP_200_OK)
def patch_task(
    task_id: int,
    payload: TaskUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskResponse:
    """Update a task owned by the authenticated user."""
    return update_task(db=db, user_id=current_user.id, task_id=task_id, payload=payload)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a task owned by the authenticated user."""
    delete_task(db=db, user_id=current_user.id, task_id=task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{task_id}/subtasks",
    response_model=SubtaskResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_subtask(
    task_id: int,
    payload: SubtaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SubtaskResponse:
    """Create a subtask under a user-owned task."""
    subtask = create_subtask(
        db=db, user_id=current_user.id, task_id=task_id, payload=payload
    )
    return SubtaskResponse.model_validate(subtask)


@router.patch(
    "/{task_id}/subtasks/{subtask_id}",
    response_model=SubtaskResponse,
    status_code=status.HTTP_200_OK,
)
def patch_subtask(
    task_id: int,
    subtask_id: int,
    payload: SubtaskUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SubtaskResponse:
    """Update a subtask under a user-owned task."""
    subtask = update_subtask(
        db=db,
        user_id=current_user.id,
        task_id=task_id,
        subtask_id=subtask_id,
        payload=payload,
    )
    return SubtaskResponse.model_validate(subtask)


@router.delete(
    "/{task_id}/subtasks/{subtask_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_subtask(
    task_id: int,
    subtask_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a subtask under a user-owned task."""
    delete_subtask(
        db=db, user_id=current_user.id, task_id=task_id, subtask_id=subtask_id
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
