from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.security import hash_password, verify_password
from app.models import User, UserRole
from app.schemas import UserCreate, UserPatch, UserPut, UserRegister, UserUpdate


def get_users_paginated(
    db: Session,
    current_user: User,
    page: int = 1,
    limit: int = 10,
) -> tuple[list[User], int]:
    """Retrieve users with simple pagination (10 per page) and role-based data access."""
    conditions = []
    if current_user.role == UserRole.MANAGER:
        conditions.append(or_(User.id == current_user.id, User.manager_id == current_user.id))
    elif current_user.role != UserRole.ADMIN:
        conditions.append(User.id == current_user.id)

    count_stmt = select(func.count(User.id))
    if conditions:
        count_stmt = count_stmt.where(*conditions)
    total = db.scalar(count_stmt) or 0

    offset = (page - 1) * limit
    stmt = (
        select(User).options(joinedload(User.manager)).order_by(User.id).offset(offset).limit(limit)
    )
    if conditions:
        stmt = stmt.where(*conditions)

    users = list(db.scalars(stmt).all())
    return users, total


def create_user(db: Session, user_data: UserCreate) -> User:
    """Create a user with hashed password, role, and optional manager assignment."""
    data = user_data.model_dump()
    raw_password = data.pop("password")
    user = User(
        **data,
        hashed_password=hash_password(raw_password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("A user with this email already exists or invalid manager ID") from exc
    db.refresh(user)
    return user


def register_user(db: Session, register_data: UserRegister) -> User:
    """Register a new user with default EMPLOYEE role."""
    user = User(
        name=register_data.name,
        email=register_data.email,
        hashed_password=hash_password(register_data.password),
        role=UserRole.EMPLOYEE,
        manager_id=register_data.manager_id,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("A user with this email already exists") from exc
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    """Authenticate user with email and password check."""
    user = get_user_by_email(db, email)
    if not user:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user


def get_user_by_email(db: Session, email: str) -> User | None:
    """Lookup a single user by email."""
    return db.scalar(select(User).where(User.email == email))


def get_user(db: Session, user_id: int) -> User | None:
    """Lookup a single user by ID."""
    return db.scalar(select(User).where(User.id == user_id))


def list_users(
    db: Session,
    role: UserRole | None = None,
    manager_id: int | None = None,
) -> list[User]:
    """Retrieve users, optionally filtered by role and/or manager_id."""
    stmt = select(User).order_by(User.id)
    if role:
        stmt = stmt.where(User.role == role)
    if manager_id is not None:
        stmt = stmt.where(User.manager_id == manager_id)
    return list(db.scalars(stmt).all())


def get_manager_team_members(db: Session, manager_id: int) -> list[User]:
    """Retrieve all employees assigned to a specific manager."""
    stmt = select(User).where(User.manager_id == manager_id).order_by(User.id)
    return list(db.scalars(stmt).all())


def get_manager_team_user_ids(db: Session, manager_id: int) -> set[int]:
    """Get the set of user IDs comprising the manager and all their assigned employees."""
    stmt = select(User.id).where(User.manager_id == manager_id)
    sub_ids = set(db.scalars(stmt).all())
    sub_ids.add(manager_id)
    return sub_ids


def list_manager_team(db: Session, manager_id: int) -> list[User]:
    """Retrieve the manager and their team's employees."""
    stmt = (
        select(User)
        .where(or_(User.id == manager_id, User.manager_id == manager_id))
        .order_by(User.id)
    )
    return list(db.scalars(stmt).all())


def _commit_user(db: Session, user: User) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError(
            "Update conflicts with existing data (e.g. duplicate email or invalid manager ID)"
        ) from exc
    db.refresh(user)


def update_user_full(db: Session, user: User, update_data: UserPut) -> User:
    """Full update for user details (PUT). Replaces all editable user attributes."""
    data = update_data.model_dump()
    for field, value in data.items():
        setattr(user, field, value)
    _commit_user(db, user)
    return user


def update_user_partial(db: Session, user: User, update_data: UserPatch) -> User:
    """Partial update for user details (PATCH). Only modifies explicitly set fields."""
    data = update_data.model_dump(exclude_unset=True)
    if "password" in data and data["password"]:
        data["hashed_password"] = hash_password(data.pop("password"))
    elif "password" in data:
        data.pop("password")

    for field, value in data.items():
        setattr(user, field, value)
    _commit_user(db, user)
    return user


def update_user(db: Session, user: User, update_data: UserPut | UserPatch | UserUpdate) -> User:
    """Update user with full or partial payload."""
    if isinstance(update_data, UserPatch):
        return update_user_partial(db, user, update_data)
    return update_user_full(db, user, update_data)


def delete_user(db: Session, user: User) -> None:
    """Remove a user from the database."""
    db.delete(user)
    db.commit()
