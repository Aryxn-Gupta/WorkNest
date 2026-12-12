from datetime import date, datetime
from typing import Generic, TypeVar

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    computed_field,
    field_validator,
)

from app.models import JobStatus, TaskPriority, TaskStatus, UserRole, WorkspaceRole


def _strip_non_blank(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} must not be blank")
    return cleaned


def _parse_due_date_value(value: object) -> date | None:
    """Parse due_date supporting YYYY-MM-DD, DD-MM-YYYY, DD/MM/YYYY, or empty strings."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        val_str = value.strip()
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d", "%d.%m.%Y"):
            try:
                return datetime.strptime(val_str, fmt).date()
            except ValueError:
                continue
        raise ValueError("Invalid date format. Expected YYYY-MM-DD, DD-MM-YYYY, or DD/MM/YYYY")
    return value  # type: ignore[return-value]


T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int
    limit: int
    offset: int


class UserRegister(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    manager_id: int | None = Field(default=None, gt=0)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name must not be blank")
        return value


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    role: UserRole = UserRole.EMPLOYEE
    manager_id: int | None = Field(default=None, gt=0)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name must not be blank")
        return value


class UserPut(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    role: UserRole
    manager_id: int | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name must not be blank")
        return value


class UserPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    email: EmailStr | None = None
    role: UserRole | None = None
    manager_id: int | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is not None:
            value = value.strip()
            if not value:
                raise ValueError("Name must not be blank")
        return value


# Backwards compatibility alias
UserUpdate = UserPatch


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    role: UserRole
    manager_id: int | None = None
    manager_name: str | None = None


class UserProfile(UserRead):
    access_token: str = ""
    jwt_token: str = ""
    token: str = ""
    token_type: str = "bearer"


class Token(BaseModel):
    access_token: str
    jwt_token: str = ""
    token: str = ""
    token_type: str = "bearer"
    id: int | None = None
    name: str | None = None
    email: str | None = None
    role: UserRole | None = None
    manager_id: int | None = None
    user: UserProfile | UserRead


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    status: TaskStatus = TaskStatus.TODO
    priority: TaskPriority = TaskPriority.MEDIUM
    labels: str | None = Field(default=None, max_length=255)
    due_date: date | None = None
    user_id: int | None = Field(default=None, gt=0)
    workspace_id: int | None = Field(default=None, gt=0)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        return _strip_non_blank(value, "Title")

    @field_validator("due_date", mode="before")
    @classmethod
    def parse_due_date(cls, value: object) -> date | None:
        return _parse_due_date_value(value)


class TaskPut(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    status: TaskStatus
    priority: TaskPriority = TaskPriority.MEDIUM
    labels: str | None = Field(default=None, max_length=255)
    due_date: date | None = None
    user_id: int | None = Field(default=None, gt=0)
    workspace_id: int | None = Field(default=None, gt=0)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        return _strip_non_blank(value, "Title")

    @field_validator("due_date", mode="before")
    @classmethod
    def parse_due_date(cls, value: object) -> date | None:
        return _parse_due_date_value(value)


class TaskPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    labels: str | None = Field(default=None, max_length=255)
    due_date: date | None = None
    user_id: int | None = Field(default=None, gt=0)
    workspace_id: int | None = Field(default=None, gt=0)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        if value is not None:
            return _strip_non_blank(value, "Title")
        return value

    @field_validator("due_date", mode="before")
    @classmethod
    def parse_due_date(cls, value: object) -> date | None:
        return _parse_due_date_value(value)


# Backwards compatibility alias
TaskUpdate = TaskPut


class TaskStatusUpdate(BaseModel):
    status: TaskStatus


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority = TaskPriority.MEDIUM
    labels: str | None = None
    due_date: date | None
    user_id: int | None
    workspace_id: int | None = None
    created_by_id: int | None = None
    user_name: str | None = None
    reporting_manager_name: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @computed_field
    @property
    def formatted_due_date(self) -> str | None:
        """Human-readable due date formatted as DD-MM-YYYY."""
        if self.due_date:
            return self.due_date.strftime("%d-%m-%Y")
        return None


# --- Workspaces ---


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _strip_non_blank(value, "Workspace name")


class WorkspaceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is not None:
            return _strip_non_blank(value, "Workspace name")
        return value


class WorkspaceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    description: str | None = None
    owner_id: int
    created_at: datetime
    current_user_role: WorkspaceRole | None = None


class WorkspaceMemberAdd(BaseModel):
    email: EmailStr
    role: WorkspaceRole = WorkspaceRole.MEMBER


class WorkspaceMemberRoleUpdate(BaseModel):
    role: WorkspaceRole


class WorkspaceMemberRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workspace_id: int
    user_id: int
    role: WorkspaceRole
    joined_at: datetime
    user_name: str | None = None
    user_email: str | None = None


# --- Comments & Activity ---


class TaskCommentCreate(BaseModel):
    content: str = Field(min_length=1, max_length=2000)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        return _strip_non_blank(value, "Comment")


class TaskCommentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    author_id: int | None
    author_name: str | None = None
    content: str
    created_at: datetime
    updated_at: datetime


class TaskActivityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int | None
    task_id_snapshot: int
    workspace_id: int | None
    actor_id: int | None
    actor_name: str | None = None
    action: str
    details: str | None
    created_at: datetime


# --- Attachments ---


class TaskAttachmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    uploaded_by_id: int | None
    uploaded_by_name: str | None = None
    original_filename: str
    content_type: str
    size_bytes: int
    created_at: datetime


# --- Notifications & Background Jobs ---


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    workspace_id: int | None = None
    task_id: int | None = None
    title: str
    message: str
    is_read: bool
    created_at: datetime


class BackgroundJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_type: str
    payload: str
    status: JobStatus
    attempts: int
    max_attempts: int
    last_error: str | None = None
    run_at: datetime
    created_at: datetime
    updated_at: datetime


class DashboardStats(BaseModel):
    total_tasks: int
    completed_tasks: int
    pending_tasks: int
    in_progress_tasks: int
    in_review_tasks: int
    overdue_tasks: int
    my_assigned_tasks: int
    unread_notifications: int
    recent_tasks: list[TaskRead]
    upcoming_deadlines: list[TaskRead]
    recent_activities: list[TaskActivityRead]


class ApiLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    method: str
    path: str
    status_code: int
    duration_ms: float
    client_ip: str | None
    created_at: datetime
