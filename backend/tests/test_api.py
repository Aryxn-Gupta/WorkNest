from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, hash_password
from app.database import Base, get_db
from app.main import app
from app.models import User, UserRole

# In-memory SQLite for testing isolated API functionality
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
    monkeypatch.setattr("app.services.log_service.SessionLocal", TestingSessionLocal)
    Base.metadata.create_all(bind=test_engine)
    app.dependency_overrides[get_db] = override_get_db
    yield
    Base.metadata.drop_all(bind=test_engine)
    app.dependency_overrides.clear()


client = TestClient(app)


@pytest.fixture
def admin_headers():
    """Create an admin user and return Authorization headers."""
    with TestingSessionLocal() as db:
        admin = User(
            name="System Admin",
            email="admin_flow@example.com",
            hashed_password=hash_password("Secret123"),
            role=UserRole.ADMIN,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
        token = create_access_token(
            data={"sub": str(admin.id), "email": admin.email, "role": admin.role.value}
        )
        return {"Authorization": f"Bearer {token}"}


def test_health():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_dashboard_root():
    res = client.get("/")
    assert res.status_code == 200
    assert "WorkNest" in res.text


def test_user_flow_with_manager_assignment(admin_headers):
    # 1. Admin creates a Manager
    res_mgr = client.post(
        "/api/v1/users",
        json={
            "name": "Manager One",
            "email": "mgr1@example.com",
            "password": "Password123",
            "role": "MANAGER",
        },
        headers=admin_headers,
    )
    assert res_mgr.status_code == 201
    mgr_id = res_mgr.json()["id"]

    # 2. Admin creates an Employee assigned to Manager One
    res = client.post(
        "/api/v1/users",
        json={
            "name": "Alice Johnson",
            "email": "alice@example.com",
            "password": "Password123",
            "role": "EMPLOYEE",
            "manager_id": mgr_id,
        },
        headers=admin_headers,
    )
    assert res.status_code == 201
    user = res.json()
    assert user["name"] == "Alice Johnson"
    assert user["email"] == "alice@example.com"
    assert user["manager_id"] == mgr_id
    user_id = user["id"]

    # 3. Duplicate email -> 409
    res_dup = client.post(
        "/api/v1/users",
        json={"name": "Alice Duplicate", "email": "alice@example.com", "password": "Password123"},
        headers=admin_headers,
    )
    assert res_dup.status_code == 409

    # 4. Get User by ID
    res_get = client.get(f"/api/v1/users/{user_id}", headers=admin_headers)
    assert res_get.status_code == 200
    assert res_get.json()["id"] == user_id
    assert res_get.json()["manager_id"] == mgr_id

    # 5. Admin reassigns employee to another manager
    res_mgr2 = client.post(
        "/api/v1/users",
        json={
            "name": "Manager Two",
            "email": "mgr2@example.com",
            "password": "Password123",
            "role": "MANAGER",
        },
        headers=admin_headers,
    )
    mgr2_id = res_mgr2.json()["id"]

    res_patch = client.patch(
        f"/api/v1/users/{user_id}",
        json={"manager_id": mgr2_id},
        headers=admin_headers,
    )
    assert res_patch.status_code == 200
    assert res_patch.json()["manager_id"] == mgr2_id

    # 6. List Users
    res_list = client.get("/api/v1/users", headers=admin_headers)
    assert res_list.status_code == 200
    users = res_list.json()
    assert len(users) >= 3


def test_task_flow(admin_headers):
    # 1. Create a user first
    user_res = client.post(
        "/api/v1/users",
        json={"name": "Bob Builder", "email": "bob@example.com", "password": "Password123"},
        headers=admin_headers,
    )
    assert user_res.status_code == 201
    user_id = user_res.json()["id"]

    # 2. Create Task with valid user_id
    today = str(date.today())
    task_res = client.post(
        "/api/v1/tasks",
        json={
            "title": "Build foundation",
            "description": "Pour concrete and set steel",
            "status": "TODO",
            "due_date": today,
            "user_id": user_id,
        },
        headers=admin_headers,
    )
    assert task_res.status_code == 201
    task = task_res.json()
    assert task["title"] == "Build foundation"
    assert task["status"] == "TODO"
    assert task["user_id"] == user_id
    task_id = task["id"]

    # 3. Update task
    update_res = client.put(
        f"/api/v1/tasks/{task_id}",
        json={
            "title": "Build foundation updated",
            "description": "Concrete dried",
            "status": "IN_PROGRESS",
            "due_date": today,
            "user_id": user_id,
        },
        headers=admin_headers,
    )
    assert update_res.status_code == 200
    assert update_res.json()["status"] == "IN_PROGRESS"

    # 4. Delete task
    del_res = client.delete(f"/api/v1/tasks/{task_id}", headers=admin_headers)
    assert del_res.status_code == 204

    # 5. Verify task is gone
    get_res = client.get(f"/api/v1/tasks/{task_id}", headers=admin_headers)
    assert get_res.status_code == 404


def test_validation_errors(admin_headers):
    # Blank title -> 400
    res = client.post("/api/v1/tasks", json={"title": "   "}, headers=admin_headers)
    assert res.status_code == 400

    # Invalid email -> 400
    res_user = client.post(
        "/api/v1/users",
        json={"name": "Test", "email": "not-an-email"},
        headers=admin_headers,
    )
    assert res_user.status_code == 400


def test_logs_endpoint(admin_headers):
    res = client.get("/api/v1/logs", headers=admin_headers)
    assert res.status_code == 200
    assert isinstance(res.json(), list)
