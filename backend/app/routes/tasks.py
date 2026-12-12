"""Task CRUD, workflow transitions, filtering, comments, and activity history routes."""

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.pagination import build_paginated_response, resolve_page_and_limit
from app.database import get_db
from app.models import Task, TaskComment, TaskPriority, TaskStatus, User, UserRole, WorkspaceRole
from app.schemas import (
    PaginatedResponse,
    TaskActivityRead,
    TaskCommentCreate,
    TaskCommentRead,
    TaskCreate,
    TaskPatch,
    TaskPut,
    TaskRead,
)
from app.services import task_service, user_service, workspace_service
from app.services.task_service import InvalidTransitionError

router = APIRouter(prefix="/tasks", tags=["tasks"])


def _authorize_task_view(db: Session, task: Task, current_user: User) -> None:
    if task.workspace_id is not None:
        try:
            membership = workspace_service.require_workspace_member(
                db, task.workspace_id, current_user
            )
        except PermissionError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        if (
            membership.role == WorkspaceRole.MEMBER
            and task.user_id != current_user.id
            and task.created_by_id != current_user.id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Workspace members can only view tasks assigned to or created by them.",
            )
        return

    if current_user.role == UserRole.MANAGER:
        team_ids = user_service.get_manager_team_user_ids(db, current_user.id)
        if task.user_id not in team_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Managers can only view tasks belonging to their own team.",
            )
    elif current_user.role == UserRole.EMPLOYEE and task.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Employees cannot view tasks assigned to other users.",
        )


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskRead:
    """Create a task (supports both global role mode and workspace-scoped mode)."""
    if payload.workspace_id is not None:
        workspace = workspace_service.get_workspace(db, payload.workspace_id)
        if workspace is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")
        try:
            workspace_service.require_workspace_member(
                db,
                payload.workspace_id,
                current_user,
                allowed_roles=(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.MANAGER),
            )
        except PermissionError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

        if payload.user_id is not None:
            assignee_member = workspace_service.get_membership(
                db, payload.workspace_id, payload.user_id
            )
            if assignee_member is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Assignee must be a member of the workspace.",
                )
    else:
        if current_user.role not in (UserRole.ADMIN, UserRole.MANAGER):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation not permitted. Required role: ADMIN, MANAGER. Current role: {current_user.role.value}.",
            )
        if current_user.role == UserRole.MANAGER:
            team_ids = user_service.get_manager_team_user_ids(db, current_user.id)
            if payload.user_id is not None and payload.user_id not in team_ids:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Managers can only assign tasks to themselves or their own team members.",
                )

    try:
        task = task_service.create_task(db, payload, actor_id=current_user.id)
        return TaskRead.model_validate(task)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get("", response_model=PaginatedResponse[TaskRead] | list[TaskRead])
def list_tasks(
    response: Response,
    page: int | None = Query(None, ge=1, description="Page number (1-based)"),
    limit: int = Query(10, ge=1, le=100, description="Items per page (default 10)"),
    offset: int | None = Query(None, ge=0, description="Offset for pagination"),
    all_records: bool = Query(False, alias="all", description="Return unpaginated list"),
    workspace_id: int | None = Query(None, ge=1, description="Filter by workspace ID"),
    search: str | None = Query(None, description="Search in title or description"),
    status_filter: TaskStatus | None = Query(None, alias="status", description="Filter by status"),
    priority_filter: TaskPriority | None = Query(
        None, alias="priority", description="Filter by priority"
    ),
    label: str | None = Query(None, description="Filter by label"),
    assignee_id: int | None = Query(None, ge=1, description="Filter by assigned user ID"),
    sort_by: str = Query(
        "id",
        pattern="^(id|title|due_date|priority|status|created_at|updated_at)$",
        description="Sort field",
    ),
    sort_order: str = Query("asc", pattern="^(asc|desc)$", description="Sort order"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[TaskRead] | list[TaskRead]:
    """List tasks with search, filtering, sorting, and optional pagination."""
    is_paginated_requested = (page is not None or offset is not None) and not all_records

    try:
        if is_paginated_requested:
            actual_page, actual_limit = resolve_page_and_limit(page, limit, offset)
            tasks, total = task_service.get_tasks_paginated(
                db,
                current_user,
                page=actual_page,
                limit=actual_limit,
                workspace_id=workspace_id,
                search=search,
                status_filter=status_filter,
                priority_filter=priority_filter,
                label_filter=label,
                assignee_id=assignee_id,
                sort_by=sort_by,
                sort_order=sort_order,
            )
            return build_paginated_response(
                response, tasks, total, actual_page, actual_limit, TaskRead.model_validate
            )

        tasks = task_service.list_tasks(
            db,
            current_user=current_user,
            workspace_id=workspace_id,
            search=search,
            status_filter=status_filter,
            priority_filter=priority_filter,
            label_filter=label,
            assignee_id=assignee_id,
            sort_by=sort_by,
            sort_order=sort_order,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    result = [TaskRead.model_validate(t) for t in tasks]
    response.headers["X-Total-Count"] = str(len(result))
    return result


@router.get("/{task_id}", response_model=TaskRead)
def get_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskRead:
    task = task_service.get_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    _authorize_task_view(db, task, current_user)
    return TaskRead.model_validate(task)


@router.put("/{task_id}", response_model=TaskRead)
def update_task_put(
    task_id: int,
    payload: TaskPut,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskRead:
    task = task_service.get_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    if task.workspace_id is not None:
        try:
            membership = workspace_service.require_workspace_member(
                db, task.workspace_id, current_user
            )
        except PermissionError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

        if membership.role == WorkspaceRole.MEMBER:
            if task.user_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Members can only update their own assigned tasks.",
                )
            if (
                payload.title != task.title
                or payload.description != task.description
                or payload.user_id != task.user_id
                or payload.due_date != task.due_date
                or payload.priority != task.priority
                or payload.labels != task.labels
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Members can only update task status.",
                )
        elif payload.user_id is not None:
            if workspace_service.get_membership(db, task.workspace_id, payload.user_id) is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Assignee must be a member of the workspace.",
                )
    else:
        if current_user.role == UserRole.MANAGER:
            team_ids = user_service.get_manager_team_user_ids(db, current_user.id)
            if task.user_id not in team_ids:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Managers can only modify tasks belonging to their own team.",
                )
            if payload.user_id is not None and payload.user_id not in team_ids:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Managers can only assign tasks to themselves or their own team members.",
                )
        elif current_user.role == UserRole.EMPLOYEE:
            if task.user_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Employees can only update their own assigned tasks.",
                )
            if (
                payload.title != task.title
                or payload.description != task.description
                or payload.user_id != task.user_id
                or payload.due_date != task.due_date
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Employees are only permitted to update task status, not title, description, due date, or assignment.",
                )
        elif current_user.role == UserRole.ADMIN and payload.user_id is not None:
            if not user_service.get_user(db, payload.user_id):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"User with ID {payload.user_id} not found.",
                )

    try:
        updated = task_service.update_task_full(db, task, payload, actor_id=current_user.id)
        return TaskRead.model_validate(updated)
    except InvalidTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.patch("/{task_id}", response_model=TaskRead)
def update_task_patch(
    task_id: int,
    payload: TaskPatch,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskRead:
    task = task_service.get_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    fields_set = payload.model_fields_set

    if task.workspace_id is not None:
        try:
            membership = workspace_service.require_workspace_member(
                db, task.workspace_id, current_user
            )
        except PermissionError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

        if membership.role == WorkspaceRole.MEMBER:
            if task.user_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Members can only update their own assigned tasks.",
                )
            if fields_set - {"status"}:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Members can only update task status.",
                )
        elif "user_id" in fields_set and payload.user_id is not None:
            if workspace_service.get_membership(db, task.workspace_id, payload.user_id) is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Assignee must be a member of the workspace.",
                )
    else:
        if current_user.role == UserRole.MANAGER:
            team_ids = user_service.get_manager_team_user_ids(db, current_user.id)
            if task.user_id not in team_ids:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Managers can only modify tasks belonging to their own team.",
                )
            if (
                "user_id" in fields_set
                and payload.user_id is not None
                and payload.user_id not in team_ids
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Managers can only assign tasks to themselves or their own team members.",
                )
        elif current_user.role == UserRole.EMPLOYEE:
            if task.user_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Employees can only update their own assigned tasks.",
                )
            if fields_set - {"status"}:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Employees are only permitted to update task status, not title, description, due date, or assignment.",
                )
        elif (
            current_user.role == UserRole.ADMIN
            and "user_id" in fields_set
            and payload.user_id is not None
        ):
            if not user_service.get_user(db, payload.user_id):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"User with ID {payload.user_id} not found.",
                )

    try:
        updated = task_service.update_task_partial(db, task, payload, actor_id=current_user.id)
        return TaskRead.model_validate(updated)
    except InvalidTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    task = task_service.get_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    if task.workspace_id is not None:
        try:
            workspace_service.require_workspace_member(
                db,
                task.workspace_id,
                current_user,
                allowed_roles=(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.MANAGER),
            )
        except PermissionError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    else:
        if current_user.role not in (UserRole.ADMIN, UserRole.MANAGER):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only Admin or Manager can delete tasks.",
            )
        if current_user.role == UserRole.MANAGER:
            team_ids = user_service.get_manager_team_user_ids(db, current_user.id)
            if task.user_id not in team_ids:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Managers can only delete tasks belonging to their own team.",
                )

    task_service.delete_task(db, task, actor_id=current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Comments & Immutable Activity History ---


@router.get("/{task_id}/comments", response_model=list[TaskCommentRead])
def list_task_comments(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TaskCommentRead]:
    task = task_service.get_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    _authorize_task_view(db, task, current_user)
    comments = task_service.list_comments(db, task_id)
    return [TaskCommentRead.model_validate(c) for c in comments]


@router.post(
    "/{task_id}/comments",
    response_model=TaskCommentRead,
    status_code=status.HTTP_201_CREATED,
)
def add_task_comment(
    task_id: int,
    payload: TaskCommentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskCommentRead:
    task = task_service.get_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    _authorize_task_view(db, task, current_user)
    comment = task_service.add_comment(db, task, current_user, payload.content)
    return TaskCommentRead.model_validate(comment)


@router.delete("/{task_id}/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task_comment(
    task_id: int,
    comment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    task = task_service.get_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    _authorize_task_view(db, task, current_user)

    comment = db.get(TaskComment, comment_id)
    if comment is None or comment.task_id != task_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found")

    is_admin_or_owner = current_user.role == UserRole.ADMIN
    if task.workspace_id is not None:
        member = workspace_service.get_membership(db, task.workspace_id, current_user.id)
        if member and member.role in (WorkspaceRole.OWNER, WorkspaceRole.ADMIN):
            is_admin_or_owner = True

    if comment.author_id != current_user.id and not is_admin_or_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the comment author or workspace admin/owner can delete this comment.",
        )
    db.delete(comment)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{task_id}/activities", response_model=list[TaskActivityRead])
def list_task_activities(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TaskActivityRead]:
    """Read-only immutable activity log for a task."""
    task = task_service.get_task(db, task_id)
    if task is not None:
        _authorize_task_view(db, task, current_user)
    activities = task_service.list_task_activities(db, task_id)
    return [TaskActivityRead.model_validate(a) for a in activities]
