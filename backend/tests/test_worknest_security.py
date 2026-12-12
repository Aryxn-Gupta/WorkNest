"""WorkNest security, persistent token revocation, rate limiting, and dashboard metrics tests."""

from dataclasses import replace
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.rate_limit import reset_rate_limiter
from app.core.security import REVOKED_TOKENS, create_access_token, hash_password
from app.database import Base, get_db
from app.main import app
from app.models import Task, TaskPriority, TaskStatus, User, UserRole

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
def setup_database(monkeypatch):
    reset_rate_limiter()
    REVOKED_TOKENS.clear()
    monkeypatch.setattr("app.services.log_service.SessionLocal", TestingSessionLocal)
    Base.metadata.create_all(bind=test_engine)
    app.dependency_overrides[get_db] = override_get_db
    yield
    Base.metadata.drop_all(bind=test_engine)
    app.dependency_overrides.clear()


client = TestClient(app)


def test_persistent_token_revocation_on_logout() -> None:
    with TestingSessionLocal() as db:
        user = User(
            name="Sec User",
            email="sec@worknest.io",
            hashed_password=hash_password("Pass@1234"),
            role=UserRole.EMPLOYEE,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        token = create_access_token(
            data={"sub": str(user.id), "email": user.email, "role": user.role.value}
        )

    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200

    logout_res = client.post("/api/v1/auth/logout", headers=headers)
    assert logout_res.status_code == 200

    # Simulate server restart by clearing in-memory cache; DB revocation must still block!
    REVOKED_TOKENS.clear()
    me_after = client.get("/api/v1/auth/me", headers=headers)
    assert me_after.status_code == 401
    assert "revoked" in me_after.json()["detail"].lower()


def test_auth_rate_limiting(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.core.rate_limit.settings",
        replace(settings, rate_limit_auth_max=3, rate_limit_window_seconds=60),
    )
    for _ in range(3):
        res = client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@worknest.io", "password": "wrong"},
        )
        assert res.status_code == 401

    limited = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@worknest.io", "password": "wrong"},
    )
    assert limited.status_code == 429


def test_security_headers_and_dashboard_stats() -> None:
    with TestingSessionLocal() as db:
        admin = User(
            name="Admin",
            email="admin@worknest.io",
            hashed_password=hash_password("Pass@1234"),
            role=UserRole.ADMIN,
        )
        db.add(admin)
        db.flush()

        today = date.today()
        db.add_all(
            [
                Task(
                    title="Overdue Task",
                    status=TaskStatus.TODO,
                    priority=TaskPriority.URGENT,
                    due_date=today - timedelta(days=2),
                    user_id=admin.id,
                ),
                Task(
                    title="In Review Task",
                    status=TaskStatus.IN_REVIEW,
                    priority=TaskPriority.HIGH,
                    due_date=today + timedelta(days=2),
                    user_id=admin.id,
                ),
                Task(
                    title="Done Task",
                    status=TaskStatus.COMPLETED,
                    priority=TaskPriority.LOW,
                    user_id=admin.id,
                ),
            ]
        )
        db.commit()
        token = create_access_token(
            data={"sub": str(admin.id), "email": admin.email, "role": admin.role.value}
        )

    res = client.get("/api/v1/dashboard/stats", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("X-Request-ID")

    data = res.json()
    assert data["total_tasks"] == 3
    assert data["completed_tasks"] == 1
    assert data["pending_tasks"] == 1
    assert data["in_review_tasks"] == 1
    assert data["overdue_tasks"] == 1
    assert data["my_assigned_tasks"] == 3
