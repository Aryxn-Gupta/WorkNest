from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings

SECRET_KEY = settings.secret_key
ALGORITHM = settings.algorithm
ACCESS_TOKEN_EXPIRE_MINUTES = settings.access_token_expire_minutes


def hash_password(password: str) -> str:
    """Hash a plaintext password securely using bcrypt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """Generate a signed JWT access token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT access token, raising error on failure."""
    return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])


REVOKED_TOKENS: set[str] = set()


def revoke_token(token: str) -> None:
    """Revoke a token in memory."""
    if token:
        REVOKED_TOKENS.add(token)


def is_token_revoked(token: str) -> bool:
    """Check if token is in in-memory revocation list."""
    return token in REVOKED_TOKENS


def revoke_token_db(db: Session, token: str) -> None:
    """Persistently revoke a JWT token in PostgreSQL and in-memory cache."""
    if not token:
        return
    REVOKED_TOKENS.add(token)
    from app.models import RevokedToken

    existing = db.scalars(select(RevokedToken).where(RevokedToken.token == token)).first()
    if existing is None:
        db.add(RevokedToken(token=token))
        db.commit()


def is_token_revoked_db(db: Session, token: str) -> bool:
    """Check both in-memory cache and PostgreSQL revoked_tokens table."""
    if token in REVOKED_TOKENS:
        return True
    from app.models import RevokedToken

    found = db.scalars(select(RevokedToken.id).where(RevokedToken.token == token)).first()
    if found is not None:
        REVOKED_TOKENS.add(token)
        return True
    return False
