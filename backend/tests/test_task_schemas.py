from datetime import date, datetime, timezone

import pytest
from pydantic import ValidationError

from app.models import TaskStatus
from app.schemas import TaskCreate, TaskRead


def test_task_create_requires_a_non_blank_title() -> None:
    with pytest.raises(ValidationError):
        TaskCreate()

    with pytest.raises(ValidationError):
        TaskCreate(title="   ")


def test_task_create_rejects_invalid_status_and_defaults_to_todo() -> None:
    with pytest.raises(ValidationError):
        TaskCreate(title="Write tests", status="BLOCKED")

    assert TaskCreate(title="Write tests").status is TaskStatus.TODO


def test_task_create_due_date_flexible_formats() -> None:
    # 1. ISO format YYYY-MM-DD
    t1 = TaskCreate(title="Task 1", due_date="2026-10-15")
    assert t1.due_date == date(2026, 10, 15)

    # 2. DD-MM-YYYY format
    t2 = TaskCreate(title="Task 2", due_date="15-10-2026")
    assert t2.due_date == date(2026, 10, 15)

    # 3. DD/MM/YYYY format
    t3 = TaskCreate(title="Task 3", due_date="15/10/2026")
    assert t3.due_date == date(2026, 10, 15)

    # 4. Empty string or whitespace -> None
    t4 = TaskCreate(title="Task 4", due_date="")
    assert t4.due_date is None

    t5 = TaskCreate(title="Task 5", due_date="   ")
    assert t5.due_date is None

    # 5. Invalid date string raises ValidationError
    with pytest.raises(ValidationError):
        TaskCreate(title="Task 6", due_date="invalid-date")


def test_task_read_formatted_due_date() -> None:
    now = datetime.now(timezone.utc)
    task_read = TaskRead(
        id=1,
        title="Check Formatted Date",
        description=None,
        status=TaskStatus.TODO,
        due_date=date(2026, 10, 15),
        user_id=None,
        created_at=now,
        updated_at=now,
    )
    assert task_read.due_date == date(2026, 10, 15)
    assert task_read.formatted_due_date == "15-10-2026"
