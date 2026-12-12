import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, hash_password
from app.database import Base, get_db
from app.main import app
from app.models import Task, TaskStatus, User, UserRole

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


def get_headers(user_id: int, email: str, role_val: str) -> dict[str, str]:
    token = create_access_token(data={"sub": str(user_id), "email": email, "role": role_val})
    return {"Authorization": f"Bearer {token}"}


def test_users_pagination_admin():
    with TestingSessionLocal() as db:
        admin = User(
            name="Admin",
            email="admin@test.com",
            hashed_password=hash_password("Pass123"),
            role=UserRole.ADMIN,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)

        # Create 25 users
        for i in range(1, 26):
            db.add(
                User(
                    name=f"User {i:02d}",
                    email=f"user{i:02d}@test.com",
                    hashed_password=hash_password("Pass123"),
                    role=UserRole.EMPLOYEE,
                )
            )
        db.commit()
        admin_headers = get_headers(admin.id, admin.email, admin.role.value)

    # 1. Default pagination: page=1, limit=10
    res = client.get("/api/v1/users?page=1&limit=10", headers=admin_headers)
    assert res.status_code == 200
    data = res.json()
    assert "items" in data
    assert data["total"] == 26  # Admin + 25 users
    assert data["page"] == 1
    assert data["page_size"] == 10
    assert data["total_pages"] == 3
    assert len(data["items"]) == 10

    # 2. Page 2
    res_p2 = client.get("/api/v1/users?page=2&limit=10", headers=admin_headers)
    assert res_p2.status_code == 200
    data_p2 = res_p2.json()
    assert data_p2["page"] == 2
    assert len(data_p2["items"]) == 10

    # 3. Page 3 (remaining 6)
    res_p3 = client.get("/api/v1/users?page=3&limit=10", headers=admin_headers)
    assert res_p3.status_code == 200
    data_p3 = res_p3.json()
    assert data_p3["page"] == 3
    assert len(data_p3["items"]) == 6

    # 4. Offset=10 corresponds to page 2
    res_offset = client.get("/api/v1/users?offset=10", headers=admin_headers)
    assert res_offset.status_code == 200
    assert res_offset.json()["page"] == 2
    assert len(res_offset.json()["items"]) == 10


def test_tasks_pagination_role_scoping():
    with TestingSessionLocal() as db:
        mgr = User(
            name="Manager",
            email="manager@test.com",
            hashed_password=hash_password("Pass123"),
            role=UserRole.MANAGER,
        )
        db.add(mgr)
        db.commit()
        db.refresh(mgr)

        emp = User(
            name="Employee",
            email="emp@test.com",
            hashed_password=hash_password("Pass123"),
            role=UserRole.EMPLOYEE,
            manager_id=mgr.id,
        )
        other_emp = User(
            name="Other",
            email="other@test.com",
            hashed_password=hash_password("Pass123"),
            role=UserRole.EMPLOYEE,
        )
        db.add_all([emp, other_emp])
        db.commit()
        db.refresh(emp)
        db.refresh(other_emp)

        # 15 tasks for emp, 5 tasks for other_emp
        for i in range(1, 16):
            db.add(
                Task(
                    title=f"Task {i:02d}",
                    status=TaskStatus.TODO if i % 2 == 0 else TaskStatus.IN_PROGRESS,
                    user_id=emp.id,
                )
            )
        for i in range(16, 21):
            db.add(
                Task(
                    title=f"Other Task {i:02d}",
                    status=TaskStatus.COMPLETED,
                    user_id=other_emp.id,
                )
            )
        db.commit()
        emp_headers = get_headers(emp.id, emp.email, emp.role.value)
        mgr_headers = get_headers(mgr.id, mgr.email, mgr.role.value)

    # Employee sees only their 15 tasks (10 on page 1, 5 on page 2)
    emp_res = client.get("/api/v1/tasks?page=1&limit=10", headers=emp_headers)
    assert emp_res.status_code == 200
    emp_data = emp_res.json()
    assert emp_data["total"] == 15
    assert len(emp_data["items"]) == 10
    assert emp_data["total_pages"] == 2

    # Employee page 2 has remaining 5
    emp_res_p2 = client.get("/api/v1/tasks?page=2&limit=10", headers=emp_headers)
    assert emp_res_p2.status_code == 200
    assert len(emp_res_p2.json()["items"]) == 5

    # Manager sees team tasks (emp is in team, other_emp is not)
    mgr_res = client.get("/api/v1/tasks?page=1&limit=10", headers=mgr_headers)
    assert mgr_res.status_code == 200
    mgr_data = mgr_res.json()
    assert mgr_data["total"] == 15
    assert len(mgr_data["items"]) == 10
