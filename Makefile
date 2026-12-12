.PHONY: backend-dev frontend-dev test-backend test-frontend lint build docker-up

backend-dev:
	cd backend && uvicorn app.main:app --reload --port 8001

frontend-dev:
	cd frontend && npm run dev

test-backend:
	cd backend && pytest

test-frontend:
	cd frontend && npm test

lint:
	cd backend && ruff check app tests && ruff format --check app tests
	cd frontend && npm run lint && npm run typecheck

build:
	cd frontend && npm run build

docker-up:
	docker compose up --build
