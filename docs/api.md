# WorkNest API Reference (`/api/v1`)

Interactive OpenAPI / Swagger documentation is available at `/docs`.

## Health
- `GET /health` — Liveness probe (`{"status": "ok"}`)
- `GET /health/ready` — Readiness probe verifying PostgreSQL connectivity

## Dashboard
- `GET /api/v1/dashboard/stats` — Real-time task counts, overdue count, upcoming deadlines, and recent activities (optional `workspace_id`)

## Authentication (`/api/v1/auth`)
- `POST /api/v1/auth/register` — Register a new user (`EMPLOYEE` role, rate-limited)
- `POST /api/v1/auth/login` — Authenticate and set HttpOnly cookie + return JWT (rate-limited)
- `GET /api/v1/auth/me` — Get authenticated user profile
- `POST /api/v1/auth/logout` — Persist JWT revocation in `revoked_tokens` and clear cookie

## Workspaces (`/api/v1/workspaces`)
- `POST /api/v1/workspaces` — Create workspace (`OWNER`)
- `GET /api/v1/workspaces` — List workspaces the user belongs to
- `GET /api/v1/workspaces/{workspace_id}` — Get workspace details
- `PATCH /api/v1/workspaces/{workspace_id}` — Update workspace (`OWNER`, `ADMIN`)
- `DELETE /api/v1/workspaces/{workspace_id}` — Delete workspace (`OWNER`)
- `GET /api/v1/workspaces/{workspace_id}/members` — List members
- `POST /api/v1/workspaces/{workspace_id}/members` — Add member (`OWNER`, `ADMIN`)
- `PATCH /api/v1/workspaces/{workspace_id}/members/{user_id}` — Update member role
- `DELETE /api/v1/workspaces/{workspace_id}/members/{user_id}` — Remove member
- `GET /api/v1/workspaces/{workspace_id}/activities` — List workspace activity history

## Users, Tasks, Comments, Attachments, Notifications & Logs
- `GET / POST / PATCH / DELETE /api/v1/users` — Organizational hierarchy management
- `GET / POST / PUT / PATCH / DELETE /api/v1/tasks` — Search, filter, sort, paginate, and workflow transitions
- `GET / POST / DELETE /api/v1/tasks/{task_id}/comments` — Task comments
- `GET /api/v1/tasks/{task_id}/activities` — Immutable task activity history
- `GET / POST / DELETE /api/v1/tasks/{task_id}/attachments` & `.../download` — Validated file attachments
- `GET /api/v1/notifications`, `PATCH /{id}/read`, `POST /read-all` — In-app notifications
- `GET /api/v1/jobs`, `POST /api/v1/jobs/run` — Background jobs (`ADMIN`)
- `GET /api/v1/logs` — HTTP API audit logs (`ADMIN`)
