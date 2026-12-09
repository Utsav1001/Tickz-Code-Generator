# Contributing to Sketch2TikZ

## Development Setup

1. Fork and clone the repository.
2. Set up the backend with `uv sync --project backend` and configure `.env` from `.env.example`.
3. Set up the frontend with `cd frontend && npm install`.
4. Run tests before opening a pull request:
   ```bash
   uv run --project backend pytest tests/
   cd frontend && npm run build
   ```

## Pull Request Guidelines

- Keep backend changes covered by unit or integration tests in `tests/`.
- Do not commit `.env` files, API keys, or generated artifacts inside `backend/storage/`.
- Keep LaTeX generation deterministic and schema-validated via `backend/app/schemas/`.
