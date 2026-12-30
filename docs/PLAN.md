# Design Note — Project & Task Manager

## Stack and Why
- **Backend (Python 3.12, FastAPI, SQLAlchemy 2, Pydantic 2, Alembic):** Typed request/response validation (`422`), OpenAPI docs at `/docs`, parameterized ORM queries, and versioned data-safe migrations.
- **Database (PostgreSQL 16):** Relational constraints (`UNIQUE`, `NOT NULL`, `CASCADE`/`SET NULL`/`RESTRICT` FKs), native enums, and composite indexes (`ix_tasks_project_status_position`, `ix_notifications_recipient_read_created`).
- **File Storage:** Local Docker volume (`uploads_data` at `/data/uploads`) storing attachment and company logo binaries under random UUID keys; metadata stays in PostgreSQL.
- **Frontend (Next.js 15 App Router, React 19, CSS Modules):** File-based routing with zero UI libraries. Browser calls `/api/*` only; Next.js proxies to `http://backend:8000/api/*` (with `middlewareClientMaxBodySize: "15mb"` so 10 MB uploads + multipart headers reach FastAPI).
- **Auth (`bcrypt`, `PyJWT`):** Salted `bcrypt` hashes and signed 8-hour `HttpOnly` JWT cookies (`SameSite=Lax`, `COOKIE_SECURE`). Session revocation uses `token_version`.
- **Testing & Deployment (Pytest, HTTPX, Docker Compose):** 21 test modules (83 tests) run against an isolated `project_task_manager_test` database using real Alembic migrations.

## Application Structure
- `backend/app/core/` — `config`, `database`, `dates` (`Asia/Kolkata`), `exceptions`, `mailer` (optional Gmail SMTP `STARTTLS`), `permissions`, `security`, `uploads` (magic-byte validation).
- `backend/app/models/` — 11 tables: `companies`, `employees`, `projects`, `project_members`, `tasks`, `task_activities`, `notifications`, `attachments`, `issues`, `issue_comments`, `issue_activities`.
- `backend/app/schemas/` — Pydantic 2 input validation and output serialization (never exposes `password_hash`).
- `backend/app/repositories/` — SQL queries built on generic `BaseRepository`.
- `backend/app/services/` — business rules, `401`/`403`/`404`/`409`/`413`/`422` error mapping, and atomic commits/rollbacks.
- `backend/app/api/` — `deps.py` (`get_authenticated_user`, `get_current_user`, `require_admin`, `require_super_admin`) and thin routers under `/api`: `auth`, `companies`, `dashboard`, `employees`, `progress`, `projects`, `tasks`, `notifications`, `attachments`, `issues`, `search`, `views`.
- `backend/create_admin.py` — idempotent CLI for bootstrap Super Admin or Company Admin (`--company`).
- `frontend/` — App Router pages (`/login`, `/change-password`, `/`, `/projects`, `/projects/[id]`, `/projects/[id]/board`, `/projects/[id]/issues`, `/tasks`, `/workload`, `/calendar`, `/progress`, `/employees`, `/notifications`, `/companies`), shared components (`AuthShell`, `Navbar`, `CommandSearch`, `TaskSidePanel`, `ProjectMembers`, `ProjectAttachments`, `StateMessage`, `Badge`), and `lib/` (`api.js`, `color.js`, `status.js`).

## Database & Migrations
Managed by Alembic (`backend/alembic/versions/`, 13 revisions, head `f2a3b4c5d6e7`):
- `companies`: `id`, `name` (unique), `brand_color`, `logo_key`, `logo_content_type`, `created_at`.
- `employees`: `id`, `company_id` (FK `RESTRICT`), `name`, `username` (unique), `email` (unique), `role`, `is_admin`, `is_super_admin`, `password_hash`, `must_change_password`, `token_version`, `created_at`.
- `projects`: `id`, `company_id` (FK `RESTRICT`), `name`, `description`, `archived_at`, `archived_by` (FK `SET NULL`), `created_at`, `updated_at`.
- `project_members`: `id`, `project_id` (FK `CASCADE`), `employee_id` (FK `CASCADE`), `added_at`; unique `(project_id, employee_id)`.
- `tasks`: `id`, `project_id` (FK `CASCADE`), `assigned_to` (FK `SET NULL`), `title`, `description`, `status` (`Todo` / `In Progress` / `Review` / `Completed`), `priority` (`Low` / `Medium` / `High`), `position`, `due_date`, `completed_at`, `created_at`, `updated_at`.
- `task_activities`: `id`, `task_id` (FK `CASCADE`), `action`, `old_value`, `new_value`, `created_at` (legacy schema; runtime logging not implemented).
- `notifications`: `id`, `recipient_id` (FK `CASCADE`), `actor_id` (FK `SET NULL`), `type`, `message`, `task_id`, `project_id`, `is_read`, `created_at`.
- `attachments`: `id`, `project_id` (FK `CASCADE`), `task_id` (FK `CASCADE`, optional), `uploaded_by` (FK `SET NULL`), `original_filename`, `storage_key` (unique), `content_type`, `size_bytes`, `created_at`.
- `issues`, `issue_comments`, `issue_activities`: issue tracking with optional task link, severity (`Critical`/`High`/`Medium`/`Low`), status (`Open`/`In Progress`/`Resolved`/`Closed`), reopen timestamps, `@username` mentions, and activity history.

`is_overdue` and project health (`Delayed` if >25% open tasks overdue, `At risk` if any open task overdue, else `On track`) are calculated dynamically in `Asia/Kolkata`, never stored.

## Roles, Isolation & Cross-Company Bench
- **Super Admin** (`is_admin=true`, `is_super_admin=true`): full access across all companies, including company CRUD and branding.
- **Company Admin** (`is_admin=true`, `is_super_admin=false`): scoped to own company (`404` on foreign resource IDs, `403` on mismatched `?company_id=`), including own company branding/logo.
- **Employee** (`is_admin=false`, `is_super_admin=false`): own company read-only, can change `status` / move own assigned tasks, receives `{ id, name, role }` only from `GET /api/employees`. Project members can upload/download files, raise issues, comment with `@mentions`, and reopen issues they reported.
- **Cross-company bench staffing:** Non-admin employees with `0` open (non-Completed, non-archived) tasks are considered **On Bench**. Admins can search other companies' benched staff by qualification/role substring via `GET /api/projects/{id}/bench-candidates` (returns only `employee_id`, `name`, `role`, `company_id`, `company_name` — no email, username, password, or foreign tasks) and add them to `project_members`. Once added, tasks and issues on that project can be assigned to them; non-member or busy cross-company assignments return `422`.
- No API endpoint can set `is_admin` or `is_super_admin`. Every endpoint outside `POST /api/auth/login` and `POST /api/auth/logout` requires `get_current_user`.

## Implemented Modules & Features
- **Core:** Auth, password change & admin reset, multi-company scope, Employees, Projects, Tasks, Dashboards, Progress charts, optional SMTP reminders/alerts.
- **Module A — Notifications:** Atomic in-app notifications for task assign/reassign/status, issue raised/assigned/status/reopen, and `@username` comment mentions; unread count and paginated history.
- **Module B — Kanban Board:** `To Do` (`Todo`), `In Progress`, `Review`, `Completed`; native drag-and-drop + mobile dropdown; atomic move/reorder preserving hidden positions when filtered.
- **Module C — Project Archive:** Soft archive/restore recording `archived_at` and `archived_by`; archived projects are read-only (`409`) and excluded from dashboards, progress, alerts, and global task lists.
- **Module D — Members & Attachments:** `project_members` auto-populated on task assignment; image/PDF uploads up to 10 MB verified by magic bytes; member-checked downloads; uploader/admin deletion.
- **Module E — Issues:** Optional task link, severity/status workflow, reopen permissions, comments with `@username` mentions, and `issue_activities` history.
- **Later Additions:** Company branding (logo + color), light/dark mode, purple/magenta theme, sidebar layout, employee personal board on `/`, clickable dashboards/charts, task side panel, `Ctrl+K` global search, move undo toast, project health, Workload & Bench board, Calendar view, and cross-company bench staffing.

## Known Limitations
- `task_activities` table has no runtime logging or API endpoints.
- No self-sign-up, email forgot-password, or company delete endpoint (`ON DELETE RESTRICT`).
- External (cross-company) project members can be assigned tasks/issues on that project, but `can_access_project` currently still scopes direct project route access to the owning company and Super Admin.
- `GET /api/tasks`, `GET /api/projects/{id}/tasks`, and `GET /api/search` are unpaginated.
- Attachments and logos use a single-host Docker volume (`uploads_data`), and DB backups are manual.
- Bench qualification matching checks `employee.role` substring (no separate skills table or manual bench flag).
