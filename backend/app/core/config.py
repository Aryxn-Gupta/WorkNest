"""Centralized application configuration and environment variable validation."""

import logging
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

logger = logging.getLogger("worknest.config")

# backend/app/core/config.py -> backend/
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
PROJECT_ROOT = BACKEND_DIR.parent

for env_candidate in (BACKEND_DIR / ".env", PROJECT_ROOT / ".env"):
    if env_candidate.exists():
        load_dotenv(dotenv_path=env_candidate)
        break


@dataclass(frozen=True)
class Settings:
    """Validated runtime settings loaded from environment variables."""

    app_name: str
    environment: str
    database_url: str
    secret_key: str
    algorithm: str
    access_token_expire_minutes: int
    upload_dir: Path
    max_upload_bytes: int
    cors_origins: tuple[str, ...]
    rate_limit_auth_max: int
    rate_limit_window_seconds: int


def _load_settings() -> Settings:
    environment = os.getenv("ENVIRONMENT", "development").strip().lower()
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError(
            "DATABASE_URL environment variable is required. "
            "Set it in .env or your environment (see .env.example)."
        )

    secret_key = os.getenv("SECRET_KEY", "").strip()
    if not secret_key:
        if environment == "production":
            raise RuntimeError("SECRET_KEY environment variable is required in production.")
        logger.warning("SECRET_KEY is not set; using ephemeral development key.")
        secret_key = "dev-only-insecure-secret-key-change-me-32chars"
    elif environment == "production" and len(secret_key) < 32:
        raise RuntimeError("SECRET_KEY must be at least 32 characters in production.")

    algorithm = os.getenv("ALGORITHM", "HS256").strip() or "HS256"

    try:
        expire_minutes = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
        if expire_minutes <= 0:
            raise ValueError("must be positive")
    except ValueError as exc:
        raise RuntimeError("ACCESS_TOKEN_EXPIRE_MINUTES must be a positive integer.") from exc

    upload_dir_raw = os.getenv("UPLOAD_DIR", str(PROJECT_ROOT / "uploads")).strip()
    upload_dir = Path(upload_dir_raw)
    if not upload_dir.is_absolute():
        upload_dir = PROJECT_ROOT / upload_dir

    try:
        max_upload_mb = int(os.getenv("MAX_UPLOAD_SIZE_MB", "5"))
        if max_upload_mb <= 0:
            raise ValueError("must be positive")
    except ValueError as exc:
        raise RuntimeError("MAX_UPLOAD_SIZE_MB must be a positive integer.") from exc

    cors_raw = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000,http://127.0.0.1:8000,http://127.0.0.1:8001",
    )
    cors_origins = tuple(o.strip() for o in cors_raw.split(",") if o.strip())

    rate_max = int(os.getenv("RATE_LIMIT_AUTH_MAX", "30"))
    rate_window = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))

    return Settings(
        app_name=os.getenv("APP_NAME", "WorkNest"),
        environment=environment,
        database_url=database_url,
        secret_key=secret_key,
        algorithm=algorithm,
        access_token_expire_minutes=expire_minutes,
        upload_dir=upload_dir,
        max_upload_bytes=max_upload_mb * 1024 * 1024,
        cors_origins=cors_origins,
        rate_limit_auth_max=rate_max,
        rate_limit_window_seconds=rate_window,
    )


settings = _load_settings()
