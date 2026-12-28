# Design Note — Project & Task Manager

## Stack and Why
- **Backend (Python, FastAPI, SQLAlchemy 2, Pydantic 2, Alembic):** FastAPI provides typed request/response handling and automatic OpenAPI docs at `/docs`; SQLAlchemy 2 gives clear ORM models and parameterized queries; Pydantic 2 handles trimming and `422` validation; Alembic applies versioned, data-safe schema migrations.
- **Database (PostgreSQL 16):** Reliable relational constraints (`UNIQUE`, `NOT NULL`, foreign keys with `CASCADE` and `SET NULL`), native enum types, and indexes for task filters.
- **Frontend (Next.js App Router, CSS Modules):** Simple file-based routing and scoped CSS without heavy UI frameworks. The browser calls `/api/*` only, and Next.js rewrites requests to `http://backend:8000/api/*` inside Docker Compose to avoid CORS complexity.
- **Auth (`bcrypt`, `PyJWT`):** Minimal libraries for salted password hashing and signed 8-hour session tokens in an `HttpOnly` cookie.
- **Testing & Deployment (Pytest, HTTPX, Docker Compose):** Tests run against an isolated `project_task_manager_test` database using real Alembic migrations; Docker Compose keeps `db`, `backend`, and `frontend` reproducible across Windows WSL 2 and the Ubuntu VM.

## Application Structure
- `backend/app/core/` — environment settings, SQLAlchemy session/engine, `Asia/Kolkata` date helpers, custom exceptions, and `bcrypt`/`PyJWT` helpers.
- `backend/app/models/` — ORM tables and enums (`Employee`, `Project`, `Task`, `TaskActivity`).
- `backend/app/schemas/` — Pydantic 2 input validation and output serialization (never exposing `password_hash`).
- `backend/app/repositories/` — SQL queries built on a generic `BaseRepository` for simple, readable OOP reuse.
- `backend/app/services/` — business rules, error mapping (`401`/`404`/`409`/`422`), and transaction commits/rollbacks.
- `backend/app/api/` — `deps.py` (`get_current_user`) and thin HTTP routes under `/api`.
- `frontend/` — App Router pages (`/login`, `/`, `/projects`, `/projects/[id]`, `/employees`), shared components (`AuthShell`, `Navbar`, `StateMessage`, `Badge`), and `lib/api.js`.

## Database
Four tables managed by Alembic (`backend/alembic/versions/`):
- `employees`: `id`, `name`, `username` (unique), `email` (unique), `role`, `password_hash`, `created_at`.
- `projects`: `id`, `name`, `description`, `created_at`, `updated_at`.
- `tasks`: `id`, `project_id` (`ON DELETE CASCADE`, indexed), `assigned_to` (`ON DELETE SET NULL`, indexed), `title`, `description`, `status` (`Todo`/`In Progress`/`Completed`, indexed), `priority` (`Low`/`Medium`/`High`), `due_date` (optional), `created_at`, `updated_at`.
- `task_activities`: `id`, `task_id` (`ON DELETE CASCADE`, indexed), `action` (`CREATED`/`REASSIGNED`/`STATUS_CHANGED`), `old_value`, `new_value`, `created_at`.

`is_overdue` is calculated dynamically (`due_date < today` in `Asia/Kolkata` and `status != "Completed"`), never stored.

## API
All endpoints are mounted under `/api`:
- **Auth:** `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`.
- **Dashboard:** `GET /api/dashboard` (totals, status counts, overdue count, tasks per employee including zero-task employees and `Unassigned`).
- **Employees:** `GET /api/employees`, `GET /api/employees/{id}`, `POST /api/employees`.
- **Projects:** `GET /api/projects`, `GET /api/projects/{id}`, `POST /api/projects`, `PATCH /api/projects/{id}`, `DELETE /api/projects/{id}`, `GET /api/projects/{id}/tasks`.
- **Tasks:** `GET /api/tasks`, `POST /api/tasks`, `GET /api/tasks/{id}`, `PATCH /api/tasks/{id}`, `DELETE /api/tasks/{id}`.

Both task list endpoints support combined `status`, `assigned_to`, `unassigned=true`, escaped `search` across `title`/`description`, and sorting by `created_at`, `priority` (`CASE` rank), or `due_date` (`NULLS LAST`).

## Login
- Passwords are hashed with `bcrypt` and never stored, logged, or returned.
- Successful login sets an `HttpOnly`, `SameSite=Lax` cookie (`access_token`) signed with `SECRET_KEY` and expiring after 8 hours (`COOKIE_SECURE` controls HTTPS-only cookies).
- Every endpoint outside `/api/auth/login` and `/api/auth/logout` enforces `get_current_user` and returns `401` when unauthenticated.
- The frontend `AuthShell` checks `/api/auth/me`, redirects unauthenticated visitors to `/login`, shows the signed-in name in the top bar, and provides logout.
- There are no roles, self-sign-up, or password reset flows.

## Scope Notes
- **Activity log is not implemented.** The `task_activities` table remains in the schema from the initial migration (and initial sample rows exist in `seed.py`), but API endpoints and automatic runtime logging on task changes were intentionally skipped.
- Optional extras (health check/logging, Kanban board, nightly DB backups) were also left out of scope.
