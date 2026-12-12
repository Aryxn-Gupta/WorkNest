# WorkNest Architecture & Security Decisions

## High-Level Architecture

```mermaid
flowchart LR
    Browser["React 19 + TypeScript UI (frontend/)"] -->|REST + HttpOnly Cookie / Bearer| Nginx["Nginx Reverse Proxy"]
    Nginx -->|/api/*| API["FastAPI Backend (backend/app/main.py)"]
    API --> Middleware["Security Headers, CORS & Request ID"]
    Middleware --> Routes["API Routers (app/routes/)"]
    Routes --> Services["Service Layer (app/services/)"]
    Services --> PG[(PostgreSQL 16)]
    Services --> Storage["UUID File Storage (uploads/)"]
    Worker["Background Worker (app/worker.py)"] --> PG
```

## Security Controls

1. **HttpOnly Cookie + Persistent JWT Revocation**:
   - `/api/v1/auth/login` and `/api/v1/auth/register` set a `worknest_access_token` `HttpOnly` (`SameSite=Lax`) cookie while also returning a standard `Token` JSON payload for API clients.
   - `POST /api/v1/auth/logout` persists the revoked JWT in PostgreSQL (`revoked_tokens`) and clears the cookie.
2. **Auth Rate Limiting**:
   - `app/core/rate_limit.py` enforces per-IP sliding-window rate limits on `/api/v1/auth/login` and `/api/v1/auth/register`.
3. **Backend-Enforced Workspace & Role Isolation**:
   - Every workspace-scoped operation verifies `workspace_members` via `workspace_service.require_workspace_member`.
4. **Strict Workflow State Machine**:
   - `TODO → IN_PROGRESS → IN_REVIEW → COMPLETED` validated in `task_service.validate_status_transition`.
5. **Immutable Audit Trail (`task_activities`)**:
   - Recorded transactionally with task mutations; read-only via API.
6. **Zero-Trust File Uploads**:
   - Extension allowlist, size limit, magic-byte MIME verification, UUID4 disk filenames, and authorized downloads.
