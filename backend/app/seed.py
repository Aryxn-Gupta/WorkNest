"""Seed default demo users (Admin, Manager, Employee) into the database."""

from app.core.security import hash_password
from app.database import Base, SessionLocal, engine
from app.models import User, UserRole


def seed_default_users() -> None:
    """Create default Admin, Manager, and Employee accounts if they do not exist."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.email == "admin@example.com").first()
        if not admin:
            admin = User(
                name="Admin User",
                email="admin@example.com",
                hashed_password=hash_password("Admin@12345"),
                role=UserRole.ADMIN,
            )
            db.add(admin)
            db.flush()

        manager = db.query(User).filter(User.email == "manager@example.com").first()
        if not manager:
            manager = User(
                name="Manager User",
                email="manager@example.com",
                hashed_password=hash_password("Mgr@12345"),
                role=UserRole.MANAGER,
            )
            db.add(manager)
            db.flush()

        employee = db.query(User).filter(User.email == "employee@example.com").first()
        if not employee:
            employee = User(
                name="Employee User",
                email="employee@example.com",
                hashed_password=hash_password("Emp@12345"),
                role=UserRole.EMPLOYEE,
                manager_id=manager.id,
            )
            db.add(employee)

        db.commit()
        print(
            "Default accounts ready: admin@example.com, manager@example.com, employee@example.com"
        )
    finally:
        db.close()


if __name__ == "__main__":
    seed_default_users()
