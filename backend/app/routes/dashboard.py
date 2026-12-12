"""Dashboard analytics and real-time metrics endpoint."""

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, joinedload

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models import Notification, TaskActivity, TaskStatus, User
from app.schemas import DashboardStats, TaskActivityRead, TaskRead
from app.services import task_service

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/stats", response_model=DashboardStats)
def get_dashboard_stats(
    workspace_id: int | None = Query(None, ge=1, description="Optional workspace scope"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardStats:
    """Compute real task, deadline, notification, and activity metrics from PostgreSQL."""
    try:
        tasks = task_service.list_tasks(
            db,
            current_user=current_user,
            workspace_id=workspace_id,
            sort_by="updated_at",
            sort_order="desc",
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    today = date.today()
    next_week = today + timedelta(days=7)

    total_tasks = len(tasks)
    completed_tasks = sum(1 for t in tasks if t.status == TaskStatus.COMPLETED)
    pending_tasks = sum(1 for t in tasks if t.status == TaskStatus.TODO)
    in_progress_tasks = sum(1 for t in tasks if t.status == TaskStatus.IN_PROGRESS)
    in_review_tasks = sum(1 for t in tasks if t.status == TaskStatus.IN_REVIEW)
    overdue_tasks = sum(
        1
        for t in tasks
        if t.due_date is not None and t.due_date < today and t.status != TaskStatus.COMPLETED
    )
    my_assigned_tasks = sum(1 for t in tasks if t.user_id == current_user.id)

    unread_notifications = (
        db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == current_user.id,
                Notification.is_read.is_(False),
            )
        )
        or 0
    )

    recent_tasks = [TaskRead.model_validate(t) for t in tasks[:5]]
    upcoming_deadlines = [
        TaskRead.model_validate(t)
        for t in sorted(
            [
                t
                for t in tasks
                if t.due_date is not None
                and today <= t.due_date <= next_week
                and t.status != TaskStatus.COMPLETED
            ],
            key=lambda x: x.due_date or today,
        )[:5]
    ]

    act_stmt = select(TaskActivity).options(joinedload(TaskActivity.actor))
    if workspace_id is not None:
        act_stmt = act_stmt.where(TaskActivity.workspace_id == workspace_id)
    else:
        visible_task_ids = [t.id for t in tasks]
        if visible_task_ids:
            act_stmt = act_stmt.where(TaskActivity.task_id_snapshot.in_(visible_task_ids))
        else:
            act_stmt = act_stmt.where(TaskActivity.actor_id == current_user.id)
    act_stmt = act_stmt.order_by(desc(TaskActivity.id)).limit(10)
    recent_activities = [TaskActivityRead.model_validate(a) for a in db.scalars(act_stmt).all()]

    return DashboardStats(
        total_tasks=total_tasks,
        completed_tasks=completed_tasks,
        pending_tasks=pending_tasks,
        in_progress_tasks=in_progress_tasks,
        in_review_tasks=in_review_tasks,
        overdue_tasks=overdue_tasks,
        my_assigned_tasks=my_assigned_tasks,
        unread_notifications=unread_notifications,
        recent_tasks=recent_tasks,
        upcoming_deadlines=upcoming_deadlines,
        recent_activities=recent_activities,
    )
