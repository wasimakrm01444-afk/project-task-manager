# Design Note — Project & Task Manager

## Stack and Why
- **Backend (Python, FastAPI, SQLAlchemy 2, Pydantic 2, Alembic):** FastAPI provides typed request/response handling and automatic OpenAPI docs at `/docs`; SQLAlchemy 2 gives clear ORM models and parameterized queries; Pydantic 2 handles trimming and `422` validation; Alembic applies versioned, data-safe schema migrations.
- **Database (PostgreSQL 16):** Reliable relational constraints (`UNIQUE`, `NOT NULL`, foreign keys with `CASCADE` and `SET NULL`), native enum types, and indexes for task filters.
- **Frontend (Next.js App Router, CSS Modules):** Simple file-based routing and scoped CSS without heavy UI frameworks. The browser calls `/api/*` only, and Next.js rewrites requests to `http://backend:8000/api/*` inside Docker Compose to avoid CORS complexity.
- **Auth (`bcrypt`, `PyJWT`):** Minimal libraries for salted password hashing and signed 8-hour session tokens in an `HttpOnly` cookie.
- **Testing & Deployment (Pytest, HTTPX, Docker Compose):** Tests run against an isolated `project_task_manager_test` database using real Alembic migrations; Docker Compose keeps `db`, `backend`, and `frontend` reproducible across Windows WSL 2 and the Ubuntu VM.

## Application Structure
- `backend/app/core/` — environment settings, SQLAlchemy session/engine, `Asia/Kolkata` date helpers, custom exceptions, SMTP mailer, and `bcrypt`/`PyJWT` helpers.
- `backend/app/models/` — ORM tables and enums (`Employee`, `Project`, `Task`, `TaskActivity`).
- `backend/app/schemas/` — Pydantic 2 input validation and output serialization (never exposing `password_hash`).
- `backend/app/repositories/` — SQL queries built on a generic `BaseRepository` for simple, readable OOP reuse.
- `backend/app/services/` — business rules, error mapping (`401`/`403`/`404`/`409`/`422`), and transaction commits/rollbacks.
- `backend/app/api/` — `deps.py` (`get_current_user`, `require_admin`) and thin HTTP routes under `/api`.
- `backend/create_admin.py` — safe, repeatable script to create the `admin` account using `ADMIN_PASSWORD`.
- `frontend/` — App Router pages (`/login`, `/`, `/projects`, `/projects/[id]`, `/progress`, `/employees`), shared components (`AuthShell`, `Navbar`, `StateMessage`, `Badge`), and `lib/api.js`.

## Database
Four tables managed by Alembic (`backend/alembic/versions/`):
- `employees`: `id`, `name`, `username` (unique), `email` (unique), `role`, `is_admin` (default `false`), `password_hash`, `created_at`.
- `projects`: `id`, `name`, `description`, `created_at`, `updated_at`.
- `tasks`: `id`, `project_id` (`ON DELETE CASCADE`, indexed), `assigned_to` (`ON DELETE SET NULL`, indexed), `title`, `description`, `status` (`Todo`/`In Progress`/`Completed`, indexed), `priority` (`Low`/`Medium`/`High`), `due_date` (optional), `completed_at` (optional), `created_at`, `updated_at`.
- `task_activities`: `id`, `task_id` (`ON DELETE CASCADE`, indexed), `action` (`CREATED`/`REASSIGNED`/`STATUS_CHANGED`), `old_value`, `new_value`, `created_at`.

`is_overdue` is calculated dynamically (`due_date < today` in `Asia/Kolkata` and `status != "Completed"`), never stored.

## API
All endpoints are mounted under `/api`:
- **Auth:** `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`.
- **Dashboard:** `GET /api/dashboard` (admin only; totals, status counts, overdue count, tasks per employee excluding admins, including zero-task employees and `Unassigned`) and `GET /api/dashboard/me` (logged-in employee's own task counts and overdue-first task list).
- **Progress:** `GET /api/progress` (admin only; weekly/monthly created vs completed trends in `Asia/Kolkata`, status counts for pie chart, and per-person breakdown excluding admins).
- **Employees:** `GET /api/employees` (admin gets full non-admin list with alert counts; employee gets only `{ id, name, role }`), `GET /api/employees/{id}` (admin only), `POST /api/employees` (admin only), `POST /api/employees/{id}/alert` (admin only, optional Gmail SMTP).
- **Projects:** `GET /api/projects`, `GET /api/projects/{id}`, `GET /api/projects/{id}/tasks`; `POST /api/projects`, `PATCH /api/projects/{id}`, `DELETE /api/projects/{id}` (admin only).
- **Tasks:** `GET /api/tasks`, `GET /api/tasks/{id}`; `POST /api/tasks`, `DELETE /api/tasks/{id}`, `POST /api/tasks/{id}/remind` (admin only, optional Gmail SMTP); `PATCH /api/tasks/{id}` (admin full edit; employee can only update `status` on tasks assigned to them).

Both task list endpoints support combined `status`, `assigned_to`, `unassigned=true`, escaped `search` across `title`/`description`, and sorting by `created_at`, `priority` (`CASE` rank), or `due_date` (`NULLS LAST`).

## Login & Access Control
- Passwords are hashed with `bcrypt` and never stored, logged, or returned.
- Successful login sets an `HttpOnly`, `SameSite=Lax` cookie (`access_token`) signed with `SECRET_KEY` and expiring after 8 hours (`COOKIE_SECURE` controls HTTPS-only cookies).
- Every endpoint outside `/api/auth/login` and `/api/auth/logout` enforces `get_current_user` and returns `401` when unauthenticated.
- Two access levels enforced on the backend: **Admin** (`is_admin = true`, created by `backend/create_admin.py` using `ADMIN_PASSWORD`) has full access and is excluded from task assignments, Dashboard, and Progress; **Employee** (`is_admin = false`) sees **My dashboard**, read-only projects/tasks, can only change the `status` of their own assigned tasks, and receives `403` on admin-only routes. No API can set `is_admin`.
- The frontend `AuthShell` checks `/api/auth/me`, redirects unauthenticated visitors to `/login`, re-checks the session on navigation/focus/visibility/`403`, updates the menu to match the active user, and provides logout.
- There is no self-sign-up or password reset flow.

## Scope Notes
- **Activity log is not implemented.** The `task_activities` table remains in the schema from the initial migration (and initial sample rows exist in `seed.py`), but API endpoints and automatic runtime logging on task changes were intentionally skipped.
- Optional extras (health check/logging, Kanban board, nightly DB backups) were also left out of scope.
