# Agent Rules — Project & Task Manager

I am a beginner building this job assessment one phase at a time. Follow every rule below.

## Core Rules
- Before each phase, show your steps and wait for my OK.
- Write simple, readable code and explain it in simple English.
- Run the app and tests after coding and show the real output. Never claim something works unless you ran it.
- Never put passwords in code or Git. Do not commit or push until I say so.
- Ask before changing any decision below or adding a library.

## Agreed Stack
- Backend: Python, FastAPI, SQLAlchemy 2, Pydantic 2
- Database: PostgreSQL
- Frontend: Next.js (App Router) with CSS Modules
- Testing: Pytest
- Packaging: Docker Compose
- Hosting: Ubuntu VM on Nutanix

## Agreed Structure
- `backend/app/`: `core`, `models`, `schemas`, `repositories` (with `BaseRepository`), `services`, `api/routes`
- `backend/tests/` and `backend/seed.py`
- `frontend/`: `app`, `components`, `lib/api.js`
- Layer responsibilities: routes handle HTTP, services hold rules, repositories hold queries.

## Agreed Database Design
- `employees`: `id`, `name`, `email` (unique), `role`, `created_at`
- `projects`: `id`, `name`, `description`, `created_at`, `updated_at`
- `tasks`: `id`, `project_id` (cascade delete), `assigned_to` (set null), `title`, `description`, `status` (`Todo`, `In Progress`, `Completed`), `priority` (`Low`, `Medium`, `High`), `due_date` (optional), `created_at`, `updated_at`
- `task_activities`: `id`, `task_id` (cascade delete), `action` (`CREATED`, `REASSIGNED`, `STATUS_CHANGED`), `old_value`, `new_value`, `created_at`

## Agreed Features and Rules
- Meet every requirement in `docs/assignment.pdf` (see `docs/PLAN.md` for full plan).
- Include employee list and create with a simple page.
- Filter by status and employee, search title and description, sort by created date, priority, or due date.
- A new or changed `due_date` cannot be in the past. Overdue means due before today and not `Completed`, using `Asia/Kolkata` time. Calculate it; do not store it.
- [SKIPPED] Activity logging (Phase 6) and extra features (health check/logging, Kanban board, nightly DB backup) are skipped. Keep the existing `task_activities` table as-is.
- Trim text, reject blanks, and return clear `404`, `422`, and `409` errors.
- Dashboard shows totals, status counts, overdue count, and tasks per employee, including `Unassigned`.
- Every screen has loading, empty, and error states. No login.
- Frontend calls `/api`, which Next.js rewrites to the backend.

## After Each Phase
- Explain the changes file by file.
- Ask 3 review questions one at a time.
- Give 1 small change for me to make myself.
- Wait for me to say commit.
