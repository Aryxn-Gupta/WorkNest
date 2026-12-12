# WorkNest Setup & Deployment Guide

## Local Development

### Backend (`backend/`)
1. Create PostgreSQL database `task_management` (or your configured DB name).
2. Copy `.env.example` to `.env` at the project root and set `DATABASE_URL` and `SECRET_KEY`.
3. Install dependencies and run migrations:
   ```bash
   python -m venv .venv
   # Windows PowerShell: .\.venv\Scripts\Activate.ps1
   # macOS/Linux: source .venv/bin/activate
   pip install -r backend/requirements.txt
   cd backend
   alembic upgrade head
   python -m app.seed
   uvicorn app.main:app --reload --port 8001
   ```
4. Optional background worker:
   ```bash
   cd backend
   python -m app.worker
   ```

### Frontend (`frontend/`)
```bash
cd frontend
npm install
npm run dev
```
The Vite dev server runs on `http://localhost:5173` and proxies `/api` requests to `http://127.0.0.1:8001`.

## Docker Compose Deployment
```bash
docker compose up --build
```
Starts `db` (PostgreSQL 16), `api` (Alembic + Uvicorn), `worker` (`app.worker`), and `frontend` (Nginx serving the React build on port `80`).
