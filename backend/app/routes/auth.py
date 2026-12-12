from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.dependencies import (
    AUTH_COOKIE_NAME,
    extract_request_token,
    get_current_user,
)
from app.core.rate_limit import enforce_auth_rate_limit
from app.core.security import create_access_token, revoke_token_db
from app.database import get_db
from app.models import User
from app.schemas import Token, UserLogin, UserProfile, UserRegister
from app.services import user_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_auth_cookie(response: Response, access_token: str) -> None:
    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=access_token,
        httponly=True,
        samesite="lax",
        secure=settings.environment == "production",
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )


def _build_token_response(user: User, access_token: str) -> Token:
    user_profile = UserProfile(
        access_token=access_token,
        jwt_token=access_token,
        token=access_token,
        token_type="bearer",
        id=user.id,
        name=user.name,
        email=user.email,
        role=user.role,
        manager_id=user.manager_id,
        manager_name=user.manager.name if user.manager else None,
    )
    return Token(
        access_token=access_token,
        jwt_token=access_token,
        token=access_token,
        token_type="bearer",
        id=user.id,
        name=user.name,
        email=user.email,
        role=user.role,
        manager_id=user.manager_id,
        user=user_profile,
    )


@router.post(
    "/register",
    response_model=Token,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def register(
    payload: UserRegister,
    response: Response,
    db: Session = Depends(get_db),
) -> Token:
    """Register a new user account (defaults to EMPLOYEE role)."""
    try:
        user = user_service.register_user(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    token_data = {"sub": str(user.id), "email": user.email, "role": user.role.value}
    access_token = create_access_token(data=token_data)
    _set_auth_cookie(response, access_token)
    return _build_token_response(user, access_token)


@router.post(
    "/login",
    response_model=Token,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def login(
    payload: UserLogin,
    response: Response,
    db: Session = Depends(get_db),
) -> Token:
    """Authenticate with email and password to receive a JWT access token."""
    user = user_service.authenticate_user(db, payload.email, payload.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token_data = {"sub": str(user.id), "email": user.email, "role": user.role.value}
    access_token = create_access_token(data=token_data)
    _set_auth_cookie(response, access_token)
    return _build_token_response(user, access_token)


@router.post("/token", response_model=Token, include_in_schema=False)
def login_for_swagger(
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> Token:
    """OAuth2 compatible token endpoint for Swagger UI Authorize button."""
    user = user_service.authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username/email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token_data = {"sub": str(user.id), "email": user.email, "role": user.role.value}
    access_token = create_access_token(data=token_data)
    _set_auth_cookie(response, access_token)
    return _build_token_response(user, access_token)


@router.get("/me", response_model=UserProfile)
def get_current_user_profile(
    token: str = Depends(extract_request_token),
    current_user: User = Depends(get_current_user),
) -> UserProfile:
    """Get the currently authenticated user's profile."""
    return UserProfile(
        access_token=token,
        jwt_token=token,
        token=token,
        token_type="bearer",
        id=current_user.id,
        name=current_user.name,
        email=current_user.email,
        role=current_user.role,
        manager_id=current_user.manager_id,
        manager_name=current_user.manager.name if current_user.manager else None,
    )


@router.post("/logout")
def logout(
    response: Response,
    token: str = Depends(extract_request_token),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Logout current user session, persist token revocation, and clear HttpOnly cookie."""
    revoke_token_db(db, token)
    response.delete_cookie(key=AUTH_COOKIE_NAME, path="/")
    return {"message": "Logged out successfully", "user": current_user.email}
