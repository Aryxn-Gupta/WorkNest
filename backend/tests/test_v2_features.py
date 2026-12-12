"""Automated tests for TaskOps v2 features: workspaces, workflow, comments, activities, jobs, and attachments."""

import json
from dataclasses import replace
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.database import Base, get_db
from app.main import app
from app.models import BackgroundJob, JobStatus, User, UserRole
from app.services import job_service

TEST_DB_URL = "sqlite:///:memory:"
test_engine = create_engine(
    TEST_DB_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def setup_database(monkeypatch, tmp_path):
    monkeypatch.setattr("app.services.log_service.SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(
        "app.services.attachment_service.settings",
        replace(settings, upload_dir=tmp_path),
    )
    Base.metadata.create_all(bind=test_engine)
    app.dependency_overrides[get_db] = override_get_db
    yield
    Base.metadata.drop_all(bind=test_engine)
    app.dependency_overrides.clear()


client = TestClient(app)


def _create_user_and_headers(
    name: str, email: str, role: UserRole = UserRole.EMPLOYEE
) -> tuple[int, dict[str, str]]:
    with TestingSessionLocal() as db:
        user = User(
            name=name,
            email=email,
            hashed_password=hash_password("Pass@1234"),
            role=role,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        token = create_access_token(
            data={"sub": str(user.id), "email": user.email, "role": user.role.value}
        )
        return user.id, {"Authorization": f"Bearer {token}"}


def test_workspace_isolation_and_roles() -> None:
    _, owner_headers = _create_user_and_headers("Owner", "owner@ws.com", UserRole.EMPLOYEE)
    member_id, member_headers = _create_user_and_headers(
        "Member", "member@ws.com", UserRole.EMPLOYEE
    )
    _, outsider_headers = _create_user_and_headers("Outsider", "outsider@ws.com", UserRole.EMPLOYEE)

    ws_res = client.post(
        "/api/v1/workspaces",
        json={"name": "Platform Engineering", "description": "Core backend team"},
        headers=owner_headers,
    )
    assert ws_res.status_code == 201
    ws_id = ws_res.json()["id"]
    assert ws_res.json()["current_user_role"] == "OWNER"

    # Add member
    add_res = client.post(
        f"/api/v1/workspaces/{ws_id}/members",
        json={"email": "member@ws.com", "role": "MEMBER"},
        headers=owner_headers,
    )
    assert add_res.status_code == 201
    assert add_res.json()["user_id"] == member_id

    # Outsider cannot view workspace or members
    assert client.get(f"/api/v1/workspaces/{ws_id}", headers=outsider_headers).status_code == 403
    assert (
        client.get(f"/api/v1/workspaces/{ws_id}/members", headers=outsider_headers).status_code
        == 403
    )

    # Member can view workspace, but cannot add members or delete workspace
    assert client.get(f"/api/v1/workspaces/{ws_id}", headers=member_headers).status_code == 200
    assert (
        client.post(
            f"/api/v1/workspaces/{ws_id}/members",
            json={"email": "outsider@ws.com", "role": "MEMBER"},
            headers=member_headers,
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/workspaces/{ws_id}", headers=member_headers).status_code == 403


def test_workflow_transitions_search_filter_and_activity_immutability() -> None:
    _, owner_headers = _create_user_and_headers("Lead", "lead@flow.com", UserRole.ADMIN)
    member_id, member_headers = _create_user_and_headers("Dev", "dev@flow.com", UserRole.EMPLOYEE)

    ws_id = client.post(
        "/api/v1/workspaces",
        json={"name": "Product Sprint"},
        headers=owner_headers,
    ).json()["id"]

    client.post(
        f"/api/v1/workspaces/{ws_id}/members",
        json={"email": "dev@flow.com", "role": "MEMBER"},
        headers=owner_headers,
    )

    # Create high-priority task assigned to member
    t_res = client.post(
        "/api/v1/tasks",
        json={
            "title": "Build Payment Webhook",
            "description": "Verify Stripe signatures",
            "priority": "HIGH",
            "labels": "backend,security",
            "due_date": str(date.today() + timedelta(days=1)),
            "user_id": member_id,
            "workspace_id": ws_id,
        },
        headers=owner_headers,
    )
    assert t_res.status_code == 201
    task_id = t_res.json()["id"]

    # Invalid skip: TODO -> COMPLETED must be rejected
    bad_transition = client.patch(
        f"/api/v1/tasks/{task_id}",
        json={"status": "COMPLETED"},
        headers=member_headers,
    )
    assert bad_transition.status_code == 400
    assert "Invalid status transition" in bad_transition.json()["detail"]

    # Valid workflow: TODO -> IN_PROGRESS -> IN_REVIEW -> COMPLETED
    for next_status in ("IN_PROGRESS", "IN_REVIEW", "COMPLETED"):
        ok_res = client.patch(
            f"/api/v1/tasks/{task_id}",
            json={"status": next_status},
            headers=member_headers,
        )
        assert ok_res.status_code == 200
        assert ok_res.json()["status"] == next_status

    # Search, filter & sort
    search_res = client.get(
        f"/api/v1/tasks?workspace_id={ws_id}&search=Webhook&priority=HIGH&label=security&sort_by=priority&sort_order=desc",
        headers=owner_headers,
    )
    assert search_res.status_code == 200
    assert len(search_res.json()) == 1
    assert search_res.json()[0]["id"] == task_id

    # Comments
    c_res = client.post(
        f"/api/v1/tasks/{task_id}/comments",
        json={"content": "Signature check verified locally."},
        headers=member_headers,
    )
    assert c_res.status_code == 201
    assert len(client.get(f"/api/v1/tasks/{task_id}/comments", headers=owner_headers).json()) == 1

    # Activity history recorded and immutable
    activities = client.get(f"/api/v1/tasks/{task_id}/activities", headers=owner_headers).json()
    actions = {a["action"] for a in activities}
    assert {"CREATED", "ASSIGNED", "STATUS_CHANGED", "COMMENTED"}.issubset(actions)
    assert (
        client.delete(f"/api/v1/tasks/{task_id}/activities", headers=owner_headers).status_code
        == 405
    )


def test_notifications_and_background_jobs_with_retries() -> None:
    _, admin_headers = _create_user_and_headers("Admin", "admin@jobs.com", UserRole.ADMIN)
    emp_id, emp_headers = _create_user_and_headers("Emp", "emp@jobs.com", UserRole.EMPLOYEE)

    # Assigning a task creates notification + background job
    t_res = client.post(
        "/api/v1/tasks",
        json={
            "title": "Prepare Release Notes",
            "due_date": str(date.today()),
            "user_id": emp_id,
        },
        headers=admin_headers,
    )
    assert t_res.status_code == 201

    notifs = client.get("/api/v1/notifications", headers=emp_headers).json()
    assert len(notifs) == 1
    assert notifs[0]["is_read"] is False

    # Mark notification read
    mark_res = client.patch(f"/api/v1/notifications/{notifs[0]['id']}/read", headers=emp_headers)
    assert mark_res.status_code == 200
    assert mark_res.json()["is_read"] is True

    # Run job worker via admin endpoint
    run_res = client.post("/api/v1/jobs/run", headers=admin_headers)
    assert run_res.status_code == 200
    assert run_res.json()["succeeded"] >= 1

    # Test failed job retry -> FAILED after max_attempts
    with TestingSessionLocal() as db:
        failing_job = BackgroundJob(
            job_type="TASK_ASSIGNED_EMAIL",
            payload=json.dumps({"force_fail": True}),
            status=JobStatus.PENDING,
            max_attempts=2,
        )
        db.add(failing_job)
        db.commit()
        db.refresh(failing_job)

        first_pass = job_service.process_pending_jobs(db)
        assert first_pass["retried"] == 1
        db.refresh(failing_job)
        assert failing_job.status == JobStatus.PENDING
        assert failing_job.attempts == 1

        # Make it immediately due for second attempt
        failing_job.run_at = failing_job.created_at
        db.commit()
        second_pass = job_service.process_pending_jobs(db)
        assert second_pass["failed"] == 1
        db.refresh(failing_job)
        assert failing_job.status == JobStatus.FAILED


def test_secure_attachments_validation_and_authorization() -> None:
    _, admin_headers = _create_user_and_headers("Admin", "admin@files.com", UserRole.ADMIN)
    emp_id, emp_headers = _create_user_and_headers("Emp", "emp@files.com", UserRole.EMPLOYEE)
    _, outsider_headers = _create_user_and_headers("Outsider", "other@files.com", UserRole.EMPLOYEE)

    task_id = client.post(
        "/api/v1/tasks",
        json={"title": "Attach Architecture PDF", "user_id": emp_id},
        headers=admin_headers,
    ).json()["id"]

    # Valid PNG magic bytes
    valid_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
    up_res = client.post(
        f"/api/v1/tasks/{task_id}/attachments",
        files={"file": ("../../evil_path.png", valid_png, "image/png")},
        headers=emp_headers,
    )
    assert up_res.status_code == 201
    att = up_res.json()
    assert att["original_filename"] == "evil_path.png"
    assert att["content_type"] == "image/png"

    # Spoofed PNG (actually executable/text bytes) must be rejected
    spoof_res = client.post(
        f"/api/v1/tasks/{task_id}/attachments",
        files={"file": ("malware.png", b"MZ\x90\x00not-a-png", "image/png")},
        headers=emp_headers,
    )
    assert spoof_res.status_code == 400

    # Disallowed extension rejected
    exe_res = client.post(
        f"/api/v1/tasks/{task_id}/attachments",
        files={"file": ("run.exe", b"MZ\x90\x00", "application/octet-stream")},
        headers=emp_headers,
    )
    assert exe_res.status_code == 400

    # Outsider cannot download
    assert (
        client.get(
            f"/api/v1/tasks/{task_id}/attachments/{att['id']}/download",
            headers=outsider_headers,
        ).status_code
        == 403
    )

    # Authorized user can download
    dl_res = client.get(
        f"/api/v1/tasks/{task_id}/attachments/{att['id']}/download",
        headers=emp_headers,
    )
    assert dl_res.status_code == 200
    assert dl_res.content == valid_png
