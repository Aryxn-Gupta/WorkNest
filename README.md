# WorkNest

**One Workspace. Every Team. All Work Connected.**

WorkNest is a full-stack, multi-workspace Team Collaboration, Task Management, and Project Management SaaS platform built with **React 19 + TypeScript + Tailwind CSS** on the frontend and **FastAPI + PostgreSQL + SQLAlchemy 2.0 + Alembic** on the backend.

---

## Key Features

- **Multi-Workspace Collaboration**: Create isolated workspaces and manage `OWNER`, `ADMIN`, `MANAGER`, and `MEMBER` roles with backend-enforced access control.
- **Organizational Hierarchy**: Global `ADMIN`, `MANAGER`, and `EMPLOYEE` reporting lines (`manager_id`).
- **Task Engine & Kanban Board**: List and Kanban views, priorities (`LOW`, `MEDIUM`, `HIGH`, `URGENT`), labels, deadlines, search, filtering, sorting, and pagination.
- **Enforced Workflow State Machine**: `TODO → IN_PROGRESS → IN_REVIEW → COMPLETED` validated on the backend.
- **Comments & Immutable Activity History**: Task discussions and tamper-proof audit logs (`task_activities`).
- **Secure File Attachments**: Extension allowlist, size limit, magic-byte MIME verification, UUID filenames, and authorized downloads.
- **Notifications & Background Jobs**: Assignment notifications, deadline reminders, retry backoff, and failure tracking (`app/worker.py`).
- **Security Hardening**: HttpOnly JWT cookies, persistent PostgreSQL token revocation (`revoked_tokens`), auth rate limiting, CORS, and security headers.

## Technology Stack

- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, React Hook Form, Zod, Lucide React, Vitest, React Testing Library
- **Backend**: Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.0, Psycopg 3, Alembic, PyJWT, Bcrypt, Pytest, Ruff
- **Infrastructure**: Docker, Docker Compose, Nginx, PostgreSQL 16, GitHub Actions CI

## Architecture Overview

```mermaid
flowchart LR
    UI["React 19 + TypeScript (frontend/)"] -->|REST + HttpOnly Cookie| Nginx["Nginx Reverse Proxy"]
    Nginx -->|/api/*| API["FastAPI Backend (backend/app/main.py)"]
    API --> Auth["JWT + Persistent Revocation + Rate Limit"]
    API --> Services["Service Layer (backend/app/services/)"]
    Services --> PG[(PostgreSQL 16)]
    Services --> Uploads["UUID File Storage"]
    Worker["Background Worker (app.worker)"] --> PG
```

## Folder Structure

```text
WorkNest/
├── backend/
│   ├── alembic/                # Database migrations (0001_v2_schema, 0002_worknest_security)
│   ├── app/
│   │   ├── core/               # Config, security, dependencies, rate_limit, pagination
│   │   ├── middleware/         # Request ID & security headers
│   │   ├── routes/             # Versioned /api/v1 routers (auth, dashboard, workspaces, tasks, users, attachments, notifications, logs)
│   │   ├── services/           # Business logic & transactional operations
│   │   ├── main.py             # FastAPI application entrypoint
│   │   ├── models.py           # SQLAlchemy ORM models
│   │   ├── schemas.py          # Pydantic v2 schemas
│   │   ├── seed.py             # Demo account seeder
│   │   └── worker.py           # Background job worker
│   ├── tests/                  # Pytest suite (29 tests)
│   ├── pyproject.toml
│   └── requirements.txt
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── app/                # Router & root providers
│   │   ├── components/         # Reusable UI components
│   │   ├── features/           # Auth, Dashboard, Tasks, Workspaces, Team, Notifications, Activity, Settings
│   │   ├── layouts/            # Responsive SaaS shell with theme & workspace switcher
│   │   ├── services/           # Typed API client
│   │   └── types/              # TypeScript interfaces
│   ├── tests/                  # Vitest + React Testing Library tests
│   ├── package.json
│   └── vite.config.ts
├── infrastructure/
│   ├── docker/                 # Backend & Frontend Dockerfiles
│   └── nginx/                  # Nginx reverse proxy config
├── docs/                       # Architecture, API, Database & Setup guides
├── .github/workflows/ci.yml    # GitHub Actions CI pipeline
├── .env.example
├── .gitignore
├── CONTRIBUTING.md
├── docker-compose.yml
├── LICENSE
├── Makefile
└── README.md
```

## Quick Start (Local Development)

1. **Configure `.env`**:
   ```bash
   cp .env.example .env
   ```
2. **Start Backend** (from `backend/`):
   ```bash
   pip install -r backend/requirements.txt
   cd backend
   alembic upgrade head
   python -m app.seed
   uvicorn app.main:app --reload --port 8001
   ```
3. **Start Frontend** (from `frontend/`):
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
   Open `http://localhost:5173`.

## Docker Setup

```bash
docker compose up --build
```

## Testing & Quality Checks

- **Backend**:
  ```bash
  cd backend
  ruff check app tests
  ruff format --check app tests
  pytest
  ```
- **Frontend**:
  ```bash
  cd frontend
  npm run lint
  npm run typecheck
  npm test
  npm run build
  ```

## Known Limitations

- **Email Delivery**: `TASK_ASSIGNED_EMAIL` and `DEADLINE_REMINDER` background jobs currently log delivery events rather than connecting to an external SMTP provider.
- **Rate Limiter**: Uses an in-memory per-IP sliding window; multi-instance deployments should back rate limiting with Redis.

## Documentation

- [Architecture & Security](docs/architecture.md)
- [API Reference](docs/api.md)
- [Database Schema & Migrations](docs/database.md)
- [Setup & Deployment](docs/setup.md)
- [Contributing](CONTRIBUTING.md)

## License

Licensed under the [MIT License](LICENSE).
