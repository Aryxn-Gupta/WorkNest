from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, hash_password
from app.database import Base, get_db
from app.main import app
from app.models import User, UserRole

# Isolated in-memory SQLite database for test suite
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


def create_test_user(
    email: str,
    role: UserRole,
    password: str = "Secret123!",
    manager_id: int | None = None,
) -> User:
    """Helper to seed test users with hashed password, role, and optional manager_id."""
    with TestingSessionLocal() as db:
        user = User(
            name=f"Test {role.value}",
            email=email,
            hashed_password=hash_password(password),
            role=role,
            manager_id=manager_id,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def get_auth_headers(user: User) -> dict[str, str]:
    """Helper to generate JWT headers for an authenticated user."""
    token = create_access_token(
        data={"sub": str(user.id), "email": user.email, "role": user.role.value}
    )
    return {"Authorization": f"Bearer {token}"}


# ==========================================
# 1. AUTHENTICATION TESTS
# ==========================================


def test_user_registration_success():
    payload = {
        "name": "Jane Doe",
        "email": "jane@example.com",
        "password": "Password@123",
    }
    response = client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "jane@example.com"
    assert data["user"]["role"] == "EMPLOYEE"


def test_user_registration_duplicate_email():
    payload = {
        "name": "Jane Doe",
        "email": "jane@example.com",
        "password": "Password@123",
    }
    res1 = client.post("/api/v1/auth/register", json=payload)
    assert res1.status_code == 201

    res2 = client.post("/api/v1/auth/register", json=payload)
    assert res2.status_code == 409
    assert "already exists" in res2.json()["detail"]


def test_login_success():
    create_test_user("login_user@example.com", UserRole.EMPLOYEE, "MySecret@123")
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "login_user@example.com", "password": "MySecret@123"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["user"]["email"] == "login_user@example.com"


def test_login_invalid_password():
    create_test_user("wrong_pass@example.com", UserRole.EMPLOYEE, "CorrectPass123")
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "wrong_pass@example.com", "password": "WrongPassword"},
    )
    assert response.status_code == 401
    assert "Incorrect email or password" in response.json()["detail"]


def test_missing_and_invalid_token():
    res_missing = client.get("/api/v1/auth/me")
    assert res_missing.status_code == 401

    res_invalid = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer invalid.token.garbage"},
    )
    assert res_invalid.status_code == 401


def test_expired_token():
    user = create_test_user("expired@example.com", UserRole.EMPLOYEE)
    expired_token = create_access_token(
        data={"sub": str(user.id), "email": user.email, "role": user.role.value},
        expires_delta=timedelta(seconds=-10),
    )
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert response.status_code == 401
    assert "Token has expired" in response.json()["detail"]


# ==========================================
# 2. ROLE-BASED ACCESS CONTROL (RBAC) & TEAM SCOPING TESTS
# ==========================================


def test_admin_full_privileges_and_assignment():
    admin = create_test_user("admin@company.com", UserRole.ADMIN)
    admin_headers = get_auth_headers(admin)

    # 1. Admin creates Manager
    mgr_res = client.post(
        "/api/v1/users",
        json={
            "name": "Engineering Manager",
            "email": "eng_mgr@company.com",
            "password": "Password@123",
            "role": "MANAGER",
        },
        headers=admin_headers,
    )
    assert mgr_res.status_code == 201
    mgr_id = mgr_res.json()["id"]

    # 2. Admin creates Employee and assigns to Manager
    emp_res = client.post(
        "/api/v1/users",
        json={
            "name": "Dev Employee",
            "email": "dev@company.com",
            "password": "Password@123",
            "role": "EMPLOYEE",
            "manager_id": mgr_id,
        },
        headers=admin_headers,
    )
    assert emp_res.status_code == 201
    emp_data = emp_res.json()
    assert emp_data["manager_id"] == mgr_id
    emp_id = emp_data["id"]

    # 3. Admin can reassign Employee to another manager
    mgr2 = create_test_user("mgr2@company.com", UserRole.MANAGER)
    reassign_res = client.patch(
        f"/api/v1/users/{emp_id}",
        json={"manager_id": mgr2.id},
        headers=admin_headers,
    )
    assert reassign_res.status_code == 200
    assert reassign_res.json()["manager_id"] == mgr2.id

    # 4. Admin can view system logs
    res_logs = client.get("/api/v1/logs", headers=admin_headers)
    assert res_logs.status_code == 200


def test_manager_automatic_assignment_and_team_scoping():
    mgr1 = create_test_user("mgr1@company.com", UserRole.MANAGER)
    mgr1_headers = get_auth_headers(mgr1)

    mgr2 = create_test_user("mgr2@company.com", UserRole.MANAGER)
    get_auth_headers(mgr2)

    # 1. Manager 1 creates an Employee -> manager_id is automatically mgr1.id
    emp_res = client.post(
        "/api/v1/users",
        json={
            "name": "Team 1 Worker",
            "email": "worker1@company.com",
            "password": "Password@123",
            "role": "EMPLOYEE",
        },
        headers=mgr1_headers,
    )
    assert emp_res.status_code == 201
    emp_data = emp_res.json()
    assert emp_data["manager_id"] == mgr1.id
    emp1_id = emp_data["id"]

    # 2. Manager 1 CANNOT create a MANAGER or ADMIN (403 Forbidden)
    bad_role_res = client.post(
        "/api/v1/users",
        json={
            "name": "Illegal Manager",
            "email": "bad_mgr@company.com",
            "password": "Password@123",
            "role": "MANAGER",
        },
        headers=mgr1_headers,
    )
    assert bad_role_res.status_code == 403
    assert (
        "Managers can only create users with the 'EMPLOYEE' role" in bad_role_res.json()["detail"]
    )

    # 3. Manager 2 creates an Employee for Team 2
    emp2 = create_test_user("worker2@company.com", UserRole.EMPLOYEE, manager_id=mgr2.id)

    # 4. Manager 1 CANNOT access Manager 2's Employee (403 Forbidden)
    res_cross_view = client.get(f"/api/v1/users/{emp2.id}", headers=mgr1_headers)
    assert res_cross_view.status_code == 403
    assert (
        "Managers can only access their own profile or their team's employee data"
        in res_cross_view.json()["detail"]
    )

    # 5. Manager 1 CANNOT view Manager 2's profile (403 Forbidden)
    res_mgr2_view = client.get(f"/api/v1/users/{mgr2.id}", headers=mgr1_headers)
    assert res_mgr2_view.status_code == 403

    # 6. Manager 1 CANNOT modify or reassign Manager 2's Employee (403 Forbidden)
    res_cross_edit = client.patch(
        f"/api/v1/users/{emp2.id}",
        json={"name": "Hacked Name"},
        headers=mgr1_headers,
    )
    assert res_cross_edit.status_code == 403

    # 7. Manager 1 CANNOT delete Manager 2's Employee (403 Forbidden)
    res_cross_del = client.delete(f"/api/v1/users/{emp2.id}", headers=mgr1_headers)
    assert res_cross_del.status_code == 403

    # 8. Manager 1 CAN view their own team listing
    res_team = client.get("/api/v1/users", headers=mgr1_headers)
    assert res_team.status_code == 200
    team_ids = [u["id"] for u in res_team.json()]
    assert mgr1.id in team_ids
    assert emp1_id in team_ids
    assert emp2.id not in team_ids  # Cannot see other team's employee


def test_manager_task_isolation():
    mgr1 = create_test_user("mgr_tasks1@company.com", UserRole.MANAGER)
    mgr1_headers = get_auth_headers(mgr1)

    mgr2 = create_test_user("mgr_tasks2@company.com", UserRole.MANAGER)
    mgr2_headers = get_auth_headers(mgr2)

    emp1 = create_test_user("team1_emp@company.com", UserRole.EMPLOYEE, manager_id=mgr1.id)
    emp2 = create_test_user("team2_emp@company.com", UserRole.EMPLOYEE, manager_id=mgr2.id)

    # 1. Mgr 1 creates a task for emp1 (own team)
    task1_res = client.post(
        "/api/v1/tasks",
        json={"title": "Team 1 Sprint Goal", "status": "TODO", "user_id": emp1.id},
        headers=mgr1_headers,
    )
    assert task1_res.status_code == 201
    task1_id = task1_res.json()["id"]

    # 2. Mgr 1 CANNOT assign a task to emp2 (another manager's team) -> 403
    bad_assign_res = client.post(
        "/api/v1/tasks",
        json={"title": "Cross Team Task", "status": "TODO", "user_id": emp2.id},
        headers=mgr1_headers,
    )
    assert bad_assign_res.status_code == 403
    assert (
        "Managers can only assign tasks to themselves or their own team members"
        in bad_assign_res.json()["detail"]
    )

    # 3. Mgr 2 creates a task for emp2
    task2_res = client.post(
        "/api/v1/tasks",
        json={"title": "Team 2 Sprint Goal", "status": "TODO", "user_id": emp2.id},
        headers=mgr2_headers,
    )
    assert task2_res.status_code == 201
    task2_id = task2_res.json()["id"]

    # 4. Mgr 1 CANNOT view Mgr 2's task -> 403
    view_cross_task = client.get(f"/api/v1/tasks/{task2_id}", headers=mgr1_headers)
    assert view_cross_task.status_code == 403

    # 5. Mgr 1 CANNOT delete Mgr 2's task -> 403
    del_cross_task = client.delete(f"/api/v1/tasks/{task2_id}", headers=mgr1_headers)
    assert del_cross_task.status_code == 403

    # 6. Mgr 1 list tasks only includes Mgr 1 team tasks
    list_res = client.get("/api/v1/tasks", headers=mgr1_headers)
    assert list_res.status_code == 200
    listed_task_ids = [t["id"] for t in list_res.json()]
    assert task1_id in listed_task_ids
    assert task2_id not in listed_task_ids


def test_employee_restrictions_and_task_lifecycle():
    mgr = create_test_user("lead_mgr@company.com", UserRole.MANAGER)
    emp1 = create_test_user("emp_a@company.com", UserRole.EMPLOYEE, manager_id=mgr.id)
    emp1_headers = get_auth_headers(emp1)

    emp2 = create_test_user("emp_b@company.com", UserRole.EMPLOYEE, manager_id=mgr.id)
    emp2_headers = get_auth_headers(emp2)

    # 1. Employee cannot view other employee's profile
    res_other_profile = client.get(f"/api/v1/users/{emp2.id}", headers=emp1_headers)
    assert res_other_profile.status_code == 403

    # 2. Manager creates task for Emp 1
    task_res = client.post(
        "/api/v1/tasks",
        json={"title": "Fix bug 404", "status": "TODO", "user_id": emp1.id},
        headers=get_auth_headers(mgr),
    )
    assert task_res.status_code == 201
    task_id = task_res.json()["id"]

    # 3. Emp 1 can view and advance status
    update_res = client.put(
        f"/api/v1/tasks/{task_id}",
        json={"title": "Fix bug 404", "status": "IN_PROGRESS", "user_id": emp1.id},
        headers=emp1_headers,
    )
    assert update_res.status_code == 200
    assert update_res.json()["status"] == "IN_PROGRESS"

    # 4. Emp 2 CANNOT view or update Emp 1's task
    assert client.get(f"/api/v1/tasks/{task_id}", headers=emp2_headers).status_code == 403
    assert (
        client.put(
            f"/api/v1/tasks/{task_id}",
            json={"title": "Fix bug 404", "status": "COMPLETED", "user_id": emp1.id},
            headers=emp2_headers,
        ).status_code
        == 403
    )
