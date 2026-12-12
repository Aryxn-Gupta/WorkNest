from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_roles
from app.core.pagination import build_paginated_response, resolve_page_and_limit
from app.database import get_db
from app.models import User, UserRole
from app.schemas import PaginatedResponse, UserCreate, UserPatch, UserPut, UserRead
from app.services import user_service

router = APIRouter(prefix="/users", tags=["users"])


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> UserRead:
    """
    Create a new user:
    - Admin: can create any user role (ADMIN, MANAGER, EMPLOYEE) and assign to any manager.
    - Manager: can ONLY create users with role EMPLOYEE; manager_id is automatically set to current manager's ID.
    """
    if current_user.role == UserRole.MANAGER:
        if payload.role != UserRole.EMPLOYEE:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Managers can only create users with the 'EMPLOYEE' role.",
            )
        # Automatically save manager's ID as the employee's manager_id
        payload.manager_id = current_user.id
    else:
        # Admin creating user
        if payload.role == UserRole.EMPLOYEE and payload.manager_id is not None:
            mgr = user_service.get_user(db, payload.manager_id)
            if mgr is None or mgr.role not in (UserRole.MANAGER, UserRole.ADMIN):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Manager with ID {payload.manager_id} not found or is not a Manager.",
                )
        elif payload.role != UserRole.EMPLOYEE:
            payload.manager_id = None

    try:
        user = user_service.create_user(db, payload)
        return UserRead.model_validate(user)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get("", response_model=PaginatedResponse[UserRead] | list[UserRead])
def list_users(
    response: Response,
    page: int | None = Query(None, ge=1, description="Page number (1-based)"),
    limit: int = Query(10, ge=1, le=100, description="Items per page (default 10)"),
    offset: int | None = Query(None, ge=0, description="Offset for pagination"),
    all_records: bool = Query(False, alias="all", description="Return unpaginated list"),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> PaginatedResponse[UserRead] | list[UserRead]:
    """
    List users:
    - If pagination params are provided: returns PaginatedResponse[UserRead] (10 users per page).
    - If all_records=True or unpaginated: returns list[UserRead] (for dropdowns / backward compatibility).
    """
    is_paginated_requested = (page is not None or offset is not None) and not all_records

    if is_paginated_requested:
        actual_page, actual_limit = resolve_page_and_limit(page, limit, offset)
        users, total = user_service.get_users_paginated(
            db,
            current_user,
            page=actual_page,
            limit=actual_limit,
        )
        return build_paginated_response(
            response, users, total, actual_page, actual_limit, UserRead.model_validate
        )

    if current_user.role == UserRole.MANAGER:
        users = user_service.list_manager_team(db, current_user.id)
    else:
        users = user_service.list_users(db)

    response.headers["X-Total-Count"] = str(len(users))
    return [UserRead.model_validate(u) for u in users]


@router.get("/{user_id}", response_model=UserRead)
def get_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserRead:
    """
    Get user details by ID:
    - Admin: can view any user profile.
    - Manager: can view only their own profile or their team's employee data.
    - Employee: can only access their own profile.
    """
    if current_user.role == UserRole.EMPLOYEE and current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Employees can only access their own profile.",
        )

    target_user = user_service.get_user(db, user_id)
    if target_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if current_user.role == UserRole.MANAGER:
        if target_user.id != current_user.id and target_user.manager_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Managers can only access their own profile or their team's employee data.",
            )

    return UserRead.model_validate(target_user)


@router.put("/{user_id}", response_model=UserRead)
def update_user_put(
    user_id: int,
    payload: UserPut,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> UserRead:
    """
    Full user update (PUT):
    - Replaces all editable user attributes: name, email, role, and manager_id.
    - Admin: can update any user, change roles, assign/reassign any employee to any manager.
    - Manager: can only update employees belonging to their team; cannot change roles or manager assignment.
    """
    target_user = user_service.get_user(db, user_id)
    if target_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if current_user.id == target_user.id and payload.role != current_user.role:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot modify your own role.",
        )

    if payload.email != target_user.email:
        existing = user_service.get_user_by_email(db, payload.email)
        if existing and existing.id != target_user.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A user with this email already exists.",
            )

    if current_user.role == UserRole.MANAGER:
        if target_user.manager_id != current_user.id or target_user.role != UserRole.EMPLOYEE:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Managers can only modify employees in their own team.",
            )
        if payload.role != UserRole.EMPLOYEE:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Managers cannot modify employee roles.",
            )
        if payload.manager_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Managers cannot reassign employees to another manager.",
            )

    if current_user.role == UserRole.ADMIN:
        if payload.role != UserRole.EMPLOYEE:
            payload.manager_id = None
        elif payload.manager_id is not None and payload.manager_id > 0:
            mgr = user_service.get_user(db, payload.manager_id)
            if mgr is None or mgr.role not in (UserRole.MANAGER, UserRole.ADMIN):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Manager with ID {payload.manager_id} not found or is not a Manager.",
                )

    try:
        updated = user_service.update_user_full(db, target_user, payload)
        return UserRead.model_validate(updated)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.patch("/{user_id}", response_model=UserRead)
def update_user_patch(
    user_id: int,
    payload: UserPatch,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> UserRead:
    """
    Partial user update (PATCH):
    - Updates only fields explicitly supplied in the request body.
    - Admin: can update any user field.
    - Manager: can only update employees belonging to their team; cannot change roles or manager assignment.
    """
    target_user = user_service.get_user(db, user_id)
    if target_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    fields_set = payload.model_fields_set

    if (
        "role" in fields_set
        and current_user.id == target_user.id
        and payload.role != current_user.role
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot modify your own role.",
        )

    if "email" in fields_set and payload.email and payload.email != target_user.email:
        existing = user_service.get_user_by_email(db, payload.email)
        if existing and existing.id != target_user.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A user with this email already exists.",
            )

    if current_user.role == UserRole.MANAGER:
        if target_user.manager_id != current_user.id or target_user.role != UserRole.EMPLOYEE:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Managers can only modify employees in their own team.",
            )
        if "role" in fields_set and payload.role != UserRole.EMPLOYEE:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Managers cannot modify employee roles.",
            )
        if "manager_id" in fields_set and payload.manager_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Managers cannot reassign employees to another manager.",
            )

    if current_user.role == UserRole.ADMIN:
        if "role" in fields_set and payload.role != UserRole.EMPLOYEE:
            payload.manager_id = None
        elif (
            "manager_id" in fields_set and payload.manager_id is not None and payload.manager_id > 0
        ):
            mgr = user_service.get_user(db, payload.manager_id)
            if mgr is None or mgr.role not in (UserRole.MANAGER, UserRole.ADMIN):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Manager with ID {payload.manager_id} not found or is not a Manager.",
                )

    try:
        updated = user_service.update_user_partial(db, target_user, payload)
        return UserRead.model_validate(updated)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: int,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> Response:
    """
    Delete a user:
    - Admin: can delete any user except themselves.
    - Manager: can only delete employees belonging to their own team.
    """
    target_user = user_service.get_user(db, user_id)
    if target_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if current_user.id == target_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete your own account.",
        )

    if current_user.role == UserRole.MANAGER:
        if target_user.manager_id != current_user.id or target_user.role != UserRole.EMPLOYEE:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Managers can only delete employees belonging to their own team.",
            )

    user_service.delete_user(db, target_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
