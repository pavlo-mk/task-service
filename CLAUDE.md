# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Install dependencies
pip install -r requirements-dev.txt

# Run locally (dev)
flask --app wsgi:app run --debug

# Run with Docker (full stack)
docker compose up

# Database migrations
flask --app wsgi:app db migrate -m "description"
flask --app wsgi:app db upgrade

# Run all tests
pytest

# Run only unit tests (no external deps needed)
pytest tests/unit/ -v

# Run integration tests (requires PostgreSQL running)
docker compose -f docker-compose.test.yml up -d
pytest tests/integration/ -v

# Coverage
pytest --cov=app --cov-report=term-missing

# Lint
ruff check .
isort --check-only .

# Security scan
bandit -r app/ -c pyproject.toml
pip-audit -r requirements.txt
```

## Architecture

**App factory** — `app/__init__.py:create_app()` initializes Flask, binds extensions, and registers flask-restx namespaces. All config comes from `app/config.py` (pydantic-settings, reads `.env`).

**Layers:**
- `app/models/` — SQLAlchemy 2.x models (User, Task). Enums: `UserRole`, `CriticalLevel`, `TaskStatus`.
- `app/services/` — Business logic. Services are plain functions (not classes). They raise `ValueError` for business rule violations, `LookupError` for not-found, `PermissionError` for auth failures.
- `app/api/v1/` — flask-restx namespaces. Routes validate requests with pydantic schemas, call services, and map exceptions to HTTP codes.

**Auth flow:** JWT stateless — 15min access token + 7day refresh. `flask-jwt-extended` handles token parsing. `get_jwt_identity()` returns the user UUID string.

**Kafka:** `app/services/kafka_producer.py` — fire-and-forget producer. Two topics: `task.created` and `task.assigned`. Errors are logged but never raise to the caller.

**Rate limiting:** `flask-limiter` with per-route overrides on auth endpoints. Storage is in-memory (switch to Redis for multi-worker prod).

**Testing:** Unit tests mock the DB and external services. Integration tests use a real PostgreSQL instance (started via `docker-compose.test.yml`). Kafka producer is always mocked in tests via `patch("app.services.task_service.produce")`.

## Authorization Rules

| Action | Who |
|---|---|
| Create task | Any authenticated user |
| Edit/delete task | Task owner or admin |
| Assign task to someone | Admin only |
| Pick up free task (unassigned) | Any authenticated user |
| See all tasks | Admin sees all; users see own + unassigned |
