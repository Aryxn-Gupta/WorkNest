"""Secure file attachment validation, storage, and retrieval."""

import re
import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.models import Task, TaskActivity, TaskAttachment, User

ALLOWED_EXTENSIONS: dict[str, str] = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".txt": "text/plain",
    ".csv": "text/csv",
    ".md": "text/markdown",
}


class AttachmentValidationError(ValueError):
    """Raised when an uploaded file fails size, extension, or content validation."""


def _sanitize_display_filename(raw_name: str | None) -> str:
    base = Path(raw_name or "file").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned[:200] or "attachment"


def _detect_actual_mime(ext: str, data: bytes) -> str:
    """Verify actual file signature (magic bytes) rather than trusting client headers."""
    if ext == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise AttachmentValidationError("File content does not match PDF signature.")
        return "application/pdf"
    if ext == ".png":
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise AttachmentValidationError("File content does not match PNG signature.")
        return "image/png"
    if ext in (".jpg", ".jpeg"):
        if not data.startswith(b"\xff\xd8\xff"):
            raise AttachmentValidationError("File content does not match JPEG signature.")
        return "image/jpeg"
    if ext in (".txt", ".csv", ".md"):
        if b"\x00" in data:
            raise AttachmentValidationError("Binary content is not allowed in text files.")
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise AttachmentValidationError("Text file must be valid UTF-8.") from exc
        return ALLOWED_EXTENSIONS[ext]

    raise AttachmentValidationError("Unsupported file extension.")


async def save_task_attachment(
    db: Session,
    task: Task,
    uploader: User,
    upload_file: UploadFile,
) -> TaskAttachment:
    """Validate, store on disk with a UUID filename, and record metadata atomically."""
    raw_name = Path(upload_file.filename or "").name
    ext = Path(raw_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise AttachmentValidationError(f"Unsupported file extension '{ext}'. Allowed: {allowed}")

    data = await upload_file.read()
    if not data:
        raise AttachmentValidationError("Uploaded file is empty.")
    if len(data) > settings.max_upload_bytes:
        max_mb = settings.max_upload_bytes // (1024 * 1024)
        raise AttachmentValidationError(f"File exceeds maximum allowed size of {max_mb} MB.")

    verified_mime = _detect_actual_mime(ext, data)
    safe_original_name = _sanitize_display_filename(raw_name)
    stored_filename = f"{uuid.uuid4().hex}{ext}"

    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    target_path = (settings.upload_dir / stored_filename).resolve()
    if settings.upload_dir.resolve() not in target_path.parents:
        raise AttachmentValidationError("Invalid storage path.")

    target_path.write_bytes(data)

    try:
        attachment = TaskAttachment(
            task_id=task.id,
            uploaded_by_id=uploader.id,
            original_filename=safe_original_name,
            stored_filename=stored_filename,
            content_type=verified_mime,
            size_bytes=len(data),
        )
        db.add(attachment)
        db.add(
            TaskActivity(
                task_id=task.id,
                task_id_snapshot=task.id,
                workspace_id=task.workspace_id,
                actor_id=uploader.id,
                action="ATTACHMENT_ADDED",
                details=f"Attached '{safe_original_name}' ({len(data)} bytes).",
            )
        )
        db.commit()
    except Exception:
        target_path.unlink(missing_ok=True)
        db.rollback()
        raise

    return db.scalars(
        select(TaskAttachment)
        .options(joinedload(TaskAttachment.uploaded_by))
        .where(TaskAttachment.id == attachment.id)
    ).one()


def list_task_attachments(db: Session, task_id: int) -> list[TaskAttachment]:
    stmt = (
        select(TaskAttachment)
        .options(joinedload(TaskAttachment.uploaded_by))
        .where(TaskAttachment.task_id == task_id)
        .order_by(TaskAttachment.id.desc())
    )
    return list(db.scalars(stmt).all())


def get_attachment_path(attachment: TaskAttachment) -> Path:
    return (settings.upload_dir / attachment.stored_filename).resolve()


def delete_attachment(db: Session, attachment: TaskAttachment) -> None:
    path = get_attachment_path(attachment)
    db.delete(attachment)
    db.commit()
    path.unlink(missing_ok=True)
