# Contributing to WorkNest

Thank you for your interest in contributing to **WorkNest**!

## Development Workflow

1. Fork the repository and create a branch from `main`:
   ```bash
   git checkout -b feat/your-feature-name
   ```
2. Set up the backend (`backend/`) and frontend (`frontend/`) following [docs/setup.md](docs/setup.md).
3. Make your changes with clear, modular code.
4. Run all quality checks before opening a pull request:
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
5. Open a Pull Request describing the change, database impact (if any), and test coverage.
