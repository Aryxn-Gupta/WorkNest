import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.background import BackgroundTask, BackgroundTasks

import app.models  # noqa: F401
from app.core.config import settings
from app.database import Base, SessionLocal, engine
from app.middleware.request_context import SecurityAndRequestIDMiddleware
from app.routes.attachments import router as attachments_router
from app.routes.auth import router as auth_router
from app.routes.dashboard import router as dashboard_router
from app.routes.logs import router as logs_router
from app.routes.notifications import jobs_router, notifications_router
from app.routes.tasks import router as tasks_router
from app.routes.users import router as users_router
from app.routes.workspaces import router as workspaces_router
from app.services.log_service import record_api_log

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("worknest")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=f"{settings.app_name} API",
    description="WorkNest — One Workspace. Every Team. All Work Connected.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(SecurityAndRequestIDMiddleware)

app.include_router(auth_router, prefix="/api/v1")
app.include_router(dashboard_router, prefix="/api/v1")
app.include_router(users_router, prefix="/api/v1")
app.include_router(workspaces_router, prefix="/api/v1")
app.include_router(tasks_router, prefix="/api/v1")
app.include_router(attachments_router, prefix="/api/v1")
app.include_router(notifications_router, prefix="/api/v1")
app.include_router(jobs_router, prefix="/api/v1")
app.include_router(logs_router, prefix="/api/v1")


@app.middleware("http")
async def log_requests_middleware(request: Request, call_next):
    start_time = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        process_time = round((time.perf_counter() - start_time) * 1000, 2)
        client_ip = request.client.host if request.client else None
        if not request.url.path.startswith("/assets") and request.url.path != "/favicon.ico":
            record_api_log(
                method=request.method,
                path=request.url.path,
                status_code=500,
                duration_ms=process_time,
                client_ip=client_ip,
            )
        raise

    process_time = round((time.perf_counter() - start_time) * 1000, 2)
    if not request.url.path.startswith("/assets") and request.url.path != "/favicon.ico":
        client_ip = request.client.host if request.client else None
        log_task = BackgroundTask(
            record_api_log,
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=process_time,
            client_ip=client_ip,
        )
        if response.background is None:
            response.background = log_task
        elif isinstance(response.background, BackgroundTasks):
            response.background.add_task(
                record_api_log,
                method=request.method,
                path=request.url.path,
                status_code=response.status_code,
                duration_ms=process_time,
                client_ip=client_ip,
            )

    return response


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    status_code = 400 if request.method == "POST" else 422
    return JSONResponse(
        status_code=status_code,
        content={"detail": jsonable_encoder(exc.errors())},
    )


@app.exception_handler(SQLAlchemyError)
async def database_exception_handler(_: Request, exc: SQLAlchemyError) -> JSONResponse:
    logger.exception("Database operation failed")
    return JSONResponse(
        status_code=500,
        content={"detail": "A database error occurred"},
    )


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
FRONTEND_DIST_DIR = PROJECT_ROOT / "frontend" / "dist"
DIST_INDEX_FILE = FRONTEND_DIST_DIR / "index.html"

if (FRONTEND_DIST_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST_DIR / "assets"), name="assets")


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    """Liveness probe."""
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"])
def readiness_check() -> JSONResponse:
    """Readiness probe verifying PostgreSQL connectivity."""
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        return JSONResponse(status_code=200, content={"status": "ok", "database": "connected"})
    except Exception as exc:
        logger.error("Readiness check failed: %s", exc)
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "database": "unreachable"},
        )


@app.get("/{full_path:path}", response_class=HTMLResponse, include_in_schema=False)
def serve_spa(full_path: str) -> HTMLResponse:
    """Serve built React SPA when present, otherwise show API info."""
    if full_path.startswith("api/"):
        return JSONResponse(status_code=404, content={"detail": "Not Found"})  # type: ignore[return-value]
    if DIST_INDEX_FILE.exists():
        return HTMLResponse(content=DIST_INDEX_FILE.read_text(encoding="utf-8"))
    return HTMLResponse(
        content="<h1>WorkNest API</h1><p>Visit <a href='/docs'>/docs</a> for API documentation.</p>"
    )
