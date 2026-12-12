# WorkNest Database Schema

## Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ WORKSPACE_MEMBERS : belongs_to
    WORKSPACES ||--o{ WORKSPACE_MEMBERS : has
    WORKSPACES ||--o{ TASKS : contains
    USERS ||--o{ TASKS : assigned_to
    TASKS ||--o{ TASK_COMMENTS : has
    TASKS ||--o{ TASK_ATTACHMENTS : has
    TASKS ||--o{ TASK_ACTIVITIES : records
    USERS ||--o{ NOTIFICATIONS : receives
```

## Alembic Migrations (`backend/alembic/versions/`)

- `0001_v2_schema.py`: Creates/upgrades `users`, `workspaces`, `workspace_members`, `tasks`, `task_comments`, `task_activities`, `task_attachments`, `notifications`, `background_jobs`, and `api_logs`.
- `0002_worknest_security.py`: Adds `revoked_tokens` table for persistent JWT revocation and aligns `api_logs.duration_ms` to `DOUBLE PRECISION` on PostgreSQL.

Run migrations from `backend/`:
```bash
alembic upgrade head
```
