import logging

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import ApiLog

logger = logging.getLogger(__name__)


def record_api_log(
    method: str,
    path: str,
    status_code: int,
    duration_ms: float,
    client_ip: str | None = None,
) -> None:
    """Save an API request log to the database safely in the background."""
    try:
        with SessionLocal() as db:
            log_entry = ApiLog(
                method=method,
                path=path,
                status_code=status_code,
                duration_ms=duration_ms,
                client_ip=client_ip,
            )
            db.add(log_entry)
            db.commit()
    except Exception as exc:
        logger.error(f"Failed to record API log into database: {exc}")


def list_recent_logs(db: Session, limit: int = 50) -> list[ApiLog]:
    """Retrieve the most recent API logs ordered by creation time."""
    stmt = select(ApiLog).order_by(desc(ApiLog.id)).limit(limit)
    return list(db.scalars(stmt).all())
