from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.database import get_db
from app.models import User, UserRole
from app.schemas import ApiLogRead
from app.services import log_service

router = APIRouter(prefix="/logs", tags=["logs"])


@router.get("", response_model=list[ApiLogRead])
def get_recent_logs(
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[ApiLogRead]:
    """Fetch recent API audit logs stored in the database (Admin only)."""
    return log_service.list_recent_logs(db, limit=limit)
