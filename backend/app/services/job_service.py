"""Background job queue processor, retry handling, and notification service."""

import json
import logging
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BackgroundJob, JobStatus, Notification, Task, TaskStatus

logger = logging.getLogger(__name__)


def _handle_job(job: BackgroundJob) -> None:
    """Execute a queued background job. Raises on simulated/real failure."""
    payload = json.loads(job.payload or "{}")
    if payload.get("force_fail"):
        raise RuntimeError("Simulated job delivery failure")

    if job.job_type == "TASK_ASSIGNED_EMAIL":
        logger.info(
            "job_executed type=%s task_id=%s assignee_id=%s",
            job.job_type,
            payload.get("task_id"),
            payload.get("assignee_id"),
        )
    elif job.job_type == "DEADLINE_REMINDER":
        logger.info(
            "job_executed type=%s task_id=%s user_id=%s",
            job.job_type,
            payload.get("task_id"),
            payload.get("user_id"),
        )
    else:
        logger.info("job_executed type=%s id=%s", job.job_type, job.id)


def process_pending_jobs(db: Session, max_jobs: int = 20) -> dict[str, int]:
    """Process due PENDING jobs with retry and failure tracking."""
    now = datetime.now(timezone.utc)
    stmt = (
        select(BackgroundJob)
        .where(BackgroundJob.status == JobStatus.PENDING, BackgroundJob.run_at <= now)
        .order_by(BackgroundJob.id.asc())
        .limit(max_jobs)
    )
    jobs = list(db.scalars(stmt).all())
    processed = 0
    succeeded = 0
    retried = 0
    failed = 0

    for job in jobs:
        processed += 1
        job.status = JobStatus.PROCESSING
        job.attempts += 1
        job.updated_at = now
        db.commit()

        try:
            _handle_job(job)
            job.status = JobStatus.COMPLETED
            job.last_error = None
            job.updated_at = datetime.now(timezone.utc)
            db.commit()
            succeeded += 1
        except Exception as exc:
            error_msg = str(exc)
            job.last_error = error_msg
            job.updated_at = datetime.now(timezone.utc)
            if job.attempts >= job.max_attempts:
                job.status = JobStatus.FAILED
                failed += 1
                logger.error(
                    "job_failed id=%s attempts=%s error=%s", job.id, job.attempts, error_msg
                )
            else:
                backoff_seconds = (2**job.attempts) * 10
                job.status = JobStatus.PENDING
                job.run_at = datetime.now(timezone.utc) + timedelta(seconds=backoff_seconds)
                retried += 1
                logger.warning(
                    "job_retry_scheduled id=%s attempt=%s backoff_s=%s error=%s",
                    job.id,
                    job.attempts,
                    backoff_seconds,
                    error_msg,
                )
            db.commit()

    return {
        "processed": processed,
        "succeeded": succeeded,
        "retried": retried,
        "failed": failed,
    }


def enqueue_deadline_reminders(db: Session) -> int:
    """Create notifications & background jobs for tasks due within 24 hours."""
    today = date.today()
    tomorrow = today + timedelta(days=1)
    stmt = select(Task).where(
        Task.user_id.is_not(None),
        Task.due_date.is_not(None),
        Task.due_date >= today,
        Task.due_date <= tomorrow,
        Task.status != TaskStatus.COMPLETED,
    )
    tasks = list(db.scalars(stmt).all())
    enqueued = 0

    for task in tasks:
        if task.user_id is None:
            continue
        existing = db.scalars(
            select(Notification).where(
                Notification.user_id == task.user_id,
                Notification.task_id == task.id,
                Notification.title == "Upcoming Task Deadline",
            )
        ).first()
        if existing is not None:
            continue

        db.add(
            Notification(
                user_id=task.user_id,
                workspace_id=task.workspace_id,
                task_id=task.id,
                title="Upcoming Task Deadline",
                message=f"Task '{task.title}' is due on {task.due_date}.",
            )
        )
        db.add(
            BackgroundJob(
                job_type="DEADLINE_REMINDER",
                payload=json.dumps(
                    {
                        "task_id": task.id,
                        "user_id": task.user_id,
                        "due_date": str(task.due_date),
                    }
                ),
                status=JobStatus.PENDING,
            )
        )
        enqueued += 1

    if enqueued:
        db.commit()
    return enqueued


def list_user_notifications(db: Session, user_id: int, limit: int = 50) -> list[Notification]:
    stmt = (
        select(Notification)
        .where(Notification.user_id == user_id)
        .order_by(Notification.id.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt).all())
