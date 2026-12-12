"""Task file attachment upload, listing, authorized download, and deletion routes."""

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models import TaskAttachment, User, UserRole, WorkspaceRole
from app.routes.tasks import _authorize_task_view
from app.schemas import TaskAttachmentRead
from app.services import attachment_service, task_service, workspace_service
from app.services.attachment_service import AttachmentValidationError

router = APIRouter(prefix="/tasks/{task_id}/attachments", tags=["attachments"])


@router.get("", response_model=list[TaskAttachmentRead])
def list_attachments(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TaskAttachmentRead]:
    task = task_service.get_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    _authorize_task_view(db, task, current_user)
    items = attachment_service.list_task_attachments(db, task_id)
    return [TaskAttachmentRead.model_validate(a) for a in items]


@router.post("", response_model=TaskAttachmentRead, status_code=status.HTTP_201_CREATED)
async def upload_attachment(
    task_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskAttachmentRead:
    task = task_service.get_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    _authorize_task_view(db, task, current_user)

    try:
        attachment = await attachment_service.save_task_attachment(db, task, current_user, file)
        return TaskAttachmentRead.model_validate(attachment)
    except AttachmentValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/{attachment_id}/download")
def download_attachment(
    task_id: int,
    attachment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    task = task_service.get_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    _authorize_task_view(db, task, current_user)

    attachment = db.get(TaskAttachment, attachment_id)
    if attachment is None or attachment.task_id != task_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attachment not found")

    file_path = attachment_service.get_attachment_path(attachment)
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File missing on disk")

    return FileResponse(
        path=file_path,
        media_type=attachment.content_type,
        filename=attachment.original_filename,
    )


@router.delete("/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_attachment(
    task_id: int,
    attachment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    task = task_service.get_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    _authorize_task_view(db, task, current_user)

    attachment = db.get(TaskAttachment, attachment_id)
    if attachment is None or attachment.task_id != task_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attachment not found")

    is_admin_or_owner = current_user.role == UserRole.ADMIN
    if task.workspace_id is not None:
        member = workspace_service.get_membership(db, task.workspace_id, current_user.id)
        if member and member.role in (WorkspaceRole.OWNER, WorkspaceRole.ADMIN):
            is_admin_or_owner = True

    if attachment.uploaded_by_id != current_user.id and not is_admin_or_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the uploader or workspace admin/owner can delete this attachment.",
        )

    attachment_service.delete_attachment(db, attachment)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
