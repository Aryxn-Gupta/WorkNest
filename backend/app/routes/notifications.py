"""Notifications and background job management routes."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_roles
from app.database import get_db
from app.models import BackgroundJob, Notification, User, UserRole
from app.schemas import BackgroundJobRead, NotificationRead
from app.services import job_service

notifications_router = APIRouter(prefix="/notifications", tags=["notifications"])
jobs_router = APIRouter(prefix="/jobs", tags=["jobs"])


@notifications_router.get("", response_model=list[NotificationRead])
def list_notifications(
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[NotificationRead]:
    items = job_service.list_user_notifications(db, current_user.id, limit=limit)
    return [NotificationRead.model_validate(n) for n in items]


@notifications_router.patch("/{notification_id}/read", response_model=NotificationRead)
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationRead:
    notification = db.get(Notification, notification_id)
    if notification is None or notification.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    notification.is_read = True
    db.commit()
    db.refresh(notification)
    return NotificationRead.model_validate(notification)


@notifications_router.post("/read-all", response_model=dict[str, int])
def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    items = list(
        db.scalars(
            select(Notification).where(
                Notification.user_id == current_user.id, Notification.is_read.is_(False)
            )
        ).all()
    )
    for item in items:
        item.is_read = True
    db.commit()
    return {"marked_read": len(items)}


@jobs_router.get("", response_model=list[BackgroundJobRead])
def list_jobs(
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[BackgroundJobRead]:
    stmt = select(BackgroundJob).order_by(BackgroundJob.id.desc()).limit(limit)
    return [BackgroundJobRead.model_validate(j) for j in db.scalars(stmt).all()]


@jobs_router.post("/run", response_model=dict[str, int])
def trigger_job_worker(
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Scan upcoming deadlines and process pending background jobs."""
    reminders = job_service.enqueue_deadline_reminders(db)
    summary = job_service.process_pending_jobs(db)
    summary["reminders_enqueued"] = reminders
    return summary
