"""Task business logic, workflow validation, filtering, and transactional audit logging."""

import json
from datetime import datetime, timezone

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models import (
    BackgroundJob,
    JobStatus,
    Notification,
    Task,
    TaskActivity,
    TaskComment,
    TaskPriority,
    TaskStatus,
    User,
    UserRole,
    WorkspaceRole,
)
from app.schemas import TaskCreate, TaskPatch, TaskPut, TaskUpdate
from app.services import workspace_service

ALLOWED_STATUS_TRANSITIONS: dict[TaskStatus, set[TaskStatus]] = {
    TaskStatus.TODO: {TaskStatus.TODO, TaskStatus.IN_PROGRESS},
    TaskStatus.IN_PROGRESS: {TaskStatus.TODO, TaskStatus.IN_PROGRESS, TaskStatus.IN_REVIEW},
    TaskStatus.IN_REVIEW: {TaskStatus.IN_PROGRESS, TaskStatus.IN_REVIEW, TaskStatus.COMPLETED},
    TaskStatus.COMPLETED: {TaskStatus.IN_REVIEW, TaskStatus.COMPLETED},
}


class InvalidTransitionError(ValueError):
    """Raised when a task status transition violates the workflow."""


def validate_status_transition(current_status: TaskStatus, new_status: TaskStatus) -> None:
    allowed = ALLOWED_STATUS_TRANSITIONS.get(current_status, set())
    if new_status not in allowed:
        allowed_str = ", ".join(s.value for s in sorted(allowed, key=lambda x: x.value))
        raise InvalidTransitionError(
            f"Invalid status transition from {current_status.value} to {new_status.value}. "
            f"Allowed targets: {allowed_str}."
        )


def _record_activity(
    db: Session,
    *,
    task_id: int | None,
    task_id_snapshot: int,
    workspace_id: int | None,
    actor_id: int | None,
    action: str,
    details: str,
) -> None:
    db.add(
        TaskActivity(
            task_id=task_id,
            task_id_snapshot=task_id_snapshot,
            workspace_id=workspace_id,
            actor_id=actor_id,
            action=action,
            details=details,
        )
    )


def _enqueue_assignment_notification(
    db: Session,
    *,
    assignee_id: int,
    task: Task,
    actor_id: int | None,
) -> None:
    db.add(
        Notification(
            user_id=assignee_id,
            workspace_id=task.workspace_id,
            task_id=task.id,
            title="New Task Assigned",
            message=f"You were assigned to task '{task.title}'.",
        )
    )
    db.add(
        BackgroundJob(
            job_type="TASK_ASSIGNED_EMAIL",
            payload=json.dumps(
                {
                    "task_id": task.id,
                    "task_title": task.title,
                    "assignee_id": assignee_id,
                    "actor_id": actor_id,
                }
            ),
            status=JobStatus.PENDING,
        )
    )


def _build_task_conditions(
    db: Session,
    current_user: User,
    *,
    workspace_id: int | None = None,
    search: str | None = None,
    status_filter: TaskStatus | None = None,
    priority_filter: TaskPriority | None = None,
    label_filter: str | None = None,
    assignee_id: int | None = None,
) -> list:
    conditions = []

    if workspace_id is not None:
        membership = workspace_service.require_workspace_member(db, workspace_id, current_user)
        conditions.append(Task.workspace_id == workspace_id)
        if membership.role == WorkspaceRole.MEMBER:
            conditions.append(
                or_(Task.user_id == current_user.id, Task.created_by_id == current_user.id)
            )
    else:
        if current_user.role == UserRole.ADMIN:
            pass
        elif current_user.role == UserRole.MANAGER:
            from app.services import user_service

            team_ids = user_service.get_manager_team_user_ids(db, current_user.id)
            conditions.append(Task.user_id.in_(team_ids))
        else:
            conditions.append(Task.user_id == current_user.id)

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        conditions.append(or_(Task.title.ilike(pattern), Task.description.ilike(pattern)))
    if status_filter is not None:
        conditions.append(Task.status == status_filter)
    if priority_filter is not None:
        conditions.append(Task.priority == priority_filter)
    if label_filter and label_filter.strip():
        conditions.append(Task.labels.ilike(f"%{label_filter.strip()}%"))
    if assignee_id is not None:
        conditions.append(Task.user_id == assignee_id)

    return conditions


def get_tasks_paginated(
    db: Session,
    current_user: User,
    page: int = 1,
    limit: int = 10,
    *,
    workspace_id: int | None = None,
    search: str | None = None,
    status_filter: TaskStatus | None = None,
    priority_filter: TaskPriority | None = None,
    label_filter: str | None = None,
    assignee_id: int | None = None,
    sort_by: str = "id",
    sort_order: str = "asc",
) -> tuple[list[Task], int]:
    """Retrieve tasks with filtering, sorting, pagination, and role/workspace scoping."""
    conditions = _build_task_conditions(
        db,
        current_user,
        workspace_id=workspace_id,
        search=search,
        status_filter=status_filter,
        priority_filter=priority_filter,
        label_filter=label_filter,
        assignee_id=assignee_id,
    )

    count_stmt = select(func.count(Task.id))
    if conditions:
        count_stmt = count_stmt.where(*conditions)
    total = db.scalar(count_stmt) or 0

    sort_column_map = {
        "id": Task.id,
        "title": Task.title,
        "due_date": Task.due_date,
        "priority": Task.priority,
        "status": Task.status,
        "created_at": Task.created_at,
        "updated_at": Task.updated_at,
    }
    sort_col = sort_column_map.get(sort_by, Task.id)
    order_expr = desc(sort_col) if sort_order.lower() == "desc" else asc(sort_col)

    offset = (page - 1) * limit
    stmt = (
        select(Task)
        .options(joinedload(Task.user).joinedload(User.manager))
        .order_by(order_expr, Task.id)
        .offset(offset)
        .limit(limit)
    )
    if conditions:
        stmt = stmt.where(*conditions)

    tasks = list(db.scalars(stmt).all())
    return tasks, total


def list_tasks(
    db: Session,
    current_user: User | None = None,
    *,
    workspace_id: int | None = None,
    search: str | None = None,
    status_filter: TaskStatus | None = None,
    priority_filter: TaskPriority | None = None,
    label_filter: str | None = None,
    assignee_id: int | None = None,
    sort_by: str = "id",
    sort_order: str = "asc",
) -> list[Task]:
    stmt = select(Task).options(joinedload(Task.user).joinedload(User.manager))
    if current_user is not None:
        conditions = _build_task_conditions(
            db,
            current_user,
            workspace_id=workspace_id,
            search=search,
            status_filter=status_filter,
            priority_filter=priority_filter,
            label_filter=label_filter,
            assignee_id=assignee_id,
        )
        if conditions:
            stmt = stmt.where(*conditions)

    sort_column_map = {
        "id": Task.id,
        "title": Task.title,
        "due_date": Task.due_date,
        "priority": Task.priority,
        "status": Task.status,
        "created_at": Task.created_at,
        "updated_at": Task.updated_at,
    }
    sort_col = sort_column_map.get(sort_by, Task.id)
    order_expr = desc(sort_col) if sort_order.lower() == "desc" else asc(sort_col)
    stmt = stmt.order_by(order_expr, Task.id)
    return list(db.scalars(stmt).all())


def get_task(db: Session, task_id: int) -> Task | None:
    return db.scalar(
        select(Task)
        .options(joinedload(Task.user).joinedload(User.manager))
        .where(Task.id == task_id)
    )


def create_task(db: Session, task_data: TaskCreate, actor_id: int | None = None) -> Task:
    """Create a task, record audit activity, and enqueue assignment notification atomically."""
    payload = task_data.model_dump()
    if actor_id is not None:
        payload["created_by_id"] = actor_id

    task = Task(**payload)
    db.add(task)
    db.flush()

    _record_activity(
        db,
        task_id=task.id,
        task_id_snapshot=task.id,
        workspace_id=task.workspace_id,
        actor_id=actor_id,
        action="CREATED",
        details=f"Task '{task.title}' created with status {task.status.value} and priority {task.priority.value}.",
    )

    if task.user_id is not None:
        _record_activity(
            db,
            task_id=task.id,
            task_id_snapshot=task.id,
            workspace_id=task.workspace_id,
            actor_id=actor_id,
            action="ASSIGNED",
            details=f"Assigned to user ID {task.user_id}.",
        )
        _enqueue_assignment_notification(db, assignee_id=task.user_id, task=task, actor_id=actor_id)

    _commit(db)
    return get_task(db, task.id) or task


def update_task_full(
    db: Session, task: Task, task_data: TaskPut, actor_id: int | None = None
) -> Task:
    """Full update for a task (PUT) with status workflow validation and audit logging."""
    old_status = task.status
    old_assignee = task.user_id

    if task_data.status != old_status:
        validate_status_transition(old_status, task_data.status)

    for field, value in task_data.model_dump().items():
        setattr(task, field, value)
    task.updated_at = datetime.now(timezone.utc)

    _apply_update_audit_and_notifications(
        db, task, old_status=old_status, old_assignee=old_assignee, actor_id=actor_id
    )
    _commit(db)
    return get_task(db, task.id) or task


def update_task_partial(
    db: Session, task: Task, task_data: TaskPatch, actor_id: int | None = None
) -> Task:
    """Partial update for a task (PATCH) with status workflow validation and audit logging."""
    old_status = task.status
    old_assignee = task.user_id
    data = task_data.model_dump(exclude_unset=True)

    if "status" in data and data["status"] is not None and data["status"] != old_status:
        validate_status_transition(old_status, data["status"])

    for field, value in data.items():
        setattr(task, field, value)
    if data:
        task.updated_at = datetime.now(timezone.utc)
        _apply_update_audit_and_notifications(
            db, task, old_status=old_status, old_assignee=old_assignee, actor_id=actor_id
        )

    _commit(db)
    return get_task(db, task.id) or task


def _apply_update_audit_and_notifications(
    db: Session,
    task: Task,
    *,
    old_status: TaskStatus,
    old_assignee: int | None,
    actor_id: int | None,
) -> None:
    if task.status != old_status:
        _record_activity(
            db,
            task_id=task.id,
            task_id_snapshot=task.id,
            workspace_id=task.workspace_id,
            actor_id=actor_id,
            action="STATUS_CHANGED",
            details=f"Status changed from {old_status.value} to {task.status.value}.",
        )
    if task.user_id != old_assignee and task.user_id is not None:
        _record_activity(
            db,
            task_id=task.id,
            task_id_snapshot=task.id,
            workspace_id=task.workspace_id,
            actor_id=actor_id,
            action="ASSIGNED",
            details=f"Reassigned to user ID {task.user_id}.",
        )
        _enqueue_assignment_notification(db, assignee_id=task.user_id, task=task, actor_id=actor_id)
    if task.status == old_status and task.user_id == old_assignee:
        _record_activity(
            db,
            task_id=task.id,
            task_id_snapshot=task.id,
            workspace_id=task.workspace_id,
            actor_id=actor_id,
            action="UPDATED",
            details=f"Task '{task.title}' details updated.",
        )


def update_task(
    db: Session,
    task: Task,
    task_data: TaskPut | TaskPatch | TaskUpdate,
    actor_id: int | None = None,
) -> Task:
    """Update task with full or partial payload."""
    if isinstance(task_data, TaskPatch):
        return update_task_partial(db, task, task_data, actor_id=actor_id)
    return update_task_full(db, task, task_data, actor_id=actor_id)


def delete_task(db: Session, task: Task, actor_id: int | None = None) -> None:
    """Delete task while preserving immutable deletion activity record."""
    _record_activity(
        db,
        task_id=None,
        task_id_snapshot=task.id,
        workspace_id=task.workspace_id,
        actor_id=actor_id,
        action="DELETED",
        details=f"Task '{task.title}' (ID {task.id}) deleted.",
    )
    db.delete(task)
    _commit(db)


# --- Comments & Activity ---


def add_comment(db: Session, task: Task, author: User, content: str) -> TaskComment:
    comment = TaskComment(task_id=task.id, author_id=author.id, content=content)
    db.add(comment)
    _record_activity(
        db,
        task_id=task.id,
        task_id_snapshot=task.id,
        workspace_id=task.workspace_id,
        actor_id=author.id,
        action="COMMENTED",
        details=f"Added a comment: {content[:120]}",
    )
    _commit(db)
    return db.scalars(
        select(TaskComment)
        .options(joinedload(TaskComment.author))
        .where(TaskComment.id == comment.id)
    ).one()


def list_comments(db: Session, task_id: int) -> list[TaskComment]:
    stmt = (
        select(TaskComment)
        .options(joinedload(TaskComment.author))
        .where(TaskComment.task_id == task_id)
        .order_by(TaskComment.id.asc())
    )
    return list(db.scalars(stmt).all())


def list_task_activities(db: Session, task_id: int) -> list[TaskActivity]:
    stmt = (
        select(TaskActivity)
        .options(joinedload(TaskActivity.actor))
        .where(TaskActivity.task_id_snapshot == task_id)
        .order_by(TaskActivity.id.desc())
    )
    return list(db.scalars(stmt).all())


def list_workspace_activities(
    db: Session, workspace_id: int, limit: int = 50
) -> list[TaskActivity]:
    stmt = (
        select(TaskActivity)
        .options(joinedload(TaskActivity.actor))
        .where(TaskActivity.workspace_id == workspace_id)
        .order_by(TaskActivity.id.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("The requested data conflicts with an existing record") from exc
