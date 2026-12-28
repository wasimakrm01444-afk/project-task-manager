# Project & Task Manager

A simple internal Project & Task Management web application built for a Junior Engineering Assessment. Team members can manage employees, organize projects, create and update tasks, search/filter/sort tasks, and view a live summary dashboard.

> **No login is required** — this is built as a lightweight internal team tool.

## Tech Stack
| Layer | Technology |
| --- | --- |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic 2 |
| Database | PostgreSQL 16 |
| Frontend | Next.js 15 (App Router), React 19, CSS Modules (no UI libraries) |
| Testing | Pytest + HTTPX (isolated `project_task_manager_test` database) |
| Containers | Docker & Docker Compose |
| Hosting | Ubuntu VM on Nutanix |

## Application Structure
```text
project-task-manager/
├── docs/
│   ├── PLAN.md                      # Build plan, agreed rules, and decisions
│   └── assignment.pdf               # Assessment brief (local only, gitignored)
├── backend/
│   ├── alembic/                     # Database migrations (Alembic)
│   │   ├── env.py
│   │   └── versions/
│   ├── app/
│   │   ├── api/routes/              # Thin HTTP routes (dashboard, employees, projects, tasks)
│   │   ├── core/                    # Config, DB session, IST dates, custom exceptions
│   │   ├── models/                  # SQLAlchemy ORM models & enums
│   │   ├── repositories/            # SQL queries (with generic BaseRepository)
│   │   ├── schemas/                 # Pydantic 2 request/response validation
│   │   ├── services/                # Business rules and transactions
│   │   └── main.py                  # FastAPI app + exception handlers (/api prefix)
│   ├── tests/                       # Pytest test suite (uses isolated *_test DB)
│   ├── alembic.ini
│   ├── Dockerfile
│   ├── pytest.ini
│   ├── requirements.txt
│   └── seed.py                      # Safe, repeatable (idempotent) sample data script
├── frontend/
│   ├── app/
│   │   ├── page.js                  # Dashboard (/)
│   │   ├── projects/page.js         # Projects list & create (/projects)
│   │   ├── projects/[id]/page.js    # Project detail & task table (/projects/[id])
│   │   ├── employees/page.js        # Employees list & add (/employees)
│   │   ├── layout.js                # Shared top navigation layout
│   │   └── globals.css              # Base office-tool palette and table/form styles
│   ├── components/                  # Navbar, StateMessage, Badge (+ CSS Modules)
│   ├── lib/api.js                   # Shared fetch helper calling /api
│   ├── next.config.mjs              # Rewrites /api/:path* -> backend:8000/api/:path*
│   └── Dockerfile
├── docker-compose.yml               # Runs db, backend, and frontend
├── .env.example                     # Safe environment template (no real passwords)
├── .gitignore
├── AGENTS.md                        # Project rules and decisions
└── README.md
```

**Why this structure?**
- **Routes** only handle HTTP inputs, status codes, and responses.
- **Services** hold business rules (not-found `404`, duplicate email `409`, past due-date `422`, overdue calculation in `Asia/Kolkata` time, partial updates).
- **Repositories** hold SQLAlchemy queries, sharing common CRUD through `BaseRepository` (simple OOP without unnecessary complexity).
- **Frontend** calls `/api/...` only; Next.js rewrites `/api/:path*` to `http://backend:8000/api/:path*`, keeping the `/api` prefix and avoiding CORS setup.

## Database Design (ER Diagram)
```mermaid
erDiagram
    employees ||--o{ tasks : "assigned_to (SET NULL)"
    projects ||--o{ tasks : "project_id (CASCADE)"
    tasks ||--o{ task_activities : "task_id (CASCADE)"

    employees {
        int id PK
        varchar(120) name "NOT NULL"
        varchar(255) email "NOT NULL, UNIQUE"
        varchar(100) role "NOT NULL"
        timestamptz created_at "NOT NULL"
    }

    projects {
        int id PK
        varchar(150) name "NOT NULL"
        text description "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
    }

    tasks {
        int id PK
        int project_id FK "NOT NULL, INDEX, ON DELETE CASCADE"
        int assigned_to FK "NULL, INDEX, ON DELETE SET NULL"
        varchar(200) title "NOT NULL"
        text description "NOT NULL (defaults to empty string in API)"
        task_status status "Todo | In Progress | Completed, INDEX"
        task_priority priority "Low | Medium | High"
        date due_date "NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
    }

    task_activities {
        int id PK
        int task_id FK "NOT NULL, INDEX, ON DELETE CASCADE"
        task_activity_action action "CREATED | REASSIGNED | STATUS_CHANGED"
        text old_value "NULL"
        text new_value "NULL"
        timestamptz created_at "NOT NULL"
    }
```

**Design notes:**
- `is_overdue` is **calculated**, never stored: `due_date < today (Asia/Kolkata)` and `status != "Completed"`.
- A new or changed `due_date` cannot be in the past (`Asia/Kolkata`). An already overdue task can still be edited as long as its `due_date` is left unchanged.
- Task `description` is optional in the API (omitted saves `""`; explicit `null` returns `422`). Task `title` is required.
- Deleting a **project** cascades and deletes its tasks (`ON DELETE CASCADE`).
- Deleting an **employee** keeps existing tasks and sets `assigned_to` to `NULL` (`ON DELETE SET NULL`).
- The `task_activities` table is kept in the schema from Phase 1; runtime activity logging (Phase 6) and optional extras were skipped to stay focused on core assessment requirements.

## API Reference
Interactive Swagger docs are available at `http://127.0.0.1:8000/docs` when running locally (or via SSH tunnel on the VM).

### Dashboard
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/dashboard` | Returns `total_projects`, `total_tasks`, `status_counts` (`todo`, `in_progress`, `completed`), `overdue_tasks`, and `tasks_per_employee` (including `0`-task employees and `Unassigned`). |

### Employees
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/employees` | List all employees. |
| `GET` | `/api/employees/{employee_id}` | Get one employee (`404` if missing). |
| `POST` | `/api/employees` | Create employee (`201`, `409` duplicate email case-insensitive, `422` blank/invalid). |

### Projects
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/projects` | List all projects. |
| `GET` | `/api/projects/{project_id}` | Get project details (`404` if missing). |
| `POST` | `/api/projects` | Create project (`201`, `422` blank). |
| `PATCH` | `/api/projects/{project_id}` | Partially update project (`200`, `404`, `422`). |
| `DELETE` | `/api/projects/{project_id}` | Delete project and cascade delete its tasks (`204`, `404`). |
| `GET` | `/api/projects/{project_id}/tasks` | List tasks for a project (`404` if project missing; `[]` if no tasks). Supports filter/search/sort query params below. |

### Tasks
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/tasks` | List all tasks across projects. Supports optional `project_id` plus filter/search/sort query params below. |
| `POST` | `/api/tasks` | Create task (`201`, `404` missing project/employee, `422` blank title, `null` description, invalid enum, or past `due_date`). |
| `GET` | `/api/tasks/{task_id}` | Get one task including calculated `is_overdue` (`404` if missing). |
| `PATCH` | `/api/tasks/{task_id}` | Partial update: change status, assign/reassign/unassign (`assigned_to: null`), edit details or due date (`200`, `404`, `422`). |
| `DELETE` | `/api/tasks/{task_id}` | Delete task (`204`, `404`). |

**Supported Query Params on `GET /api/tasks` and `GET /api/projects/{project_id}/tasks`** (all work together):
- `status`: `Todo`, `In Progress`, or `Completed`
- `assigned_to`: employee ID (`int`)
- `unassigned`: `true` to filter unassigned tasks (cannot be combined with `assigned_to` -> `422`)
- `search`: case-insensitive keyword search across `title` and `description` (SQL `%`, `_`, `\` escaped)
- `sort_by`: `created_at` (default), `priority` (ranked `Low=1`, `Medium=2`, `High=3`), or `due_date` (`NULL` due dates always last)
- `sort_order`: `asc` or `desc` (defaults to `asc` for `due_date`, `desc` for `created_at` and `priority`)

## Run Locally with Docker Compose
1. **Copy environment template** (never commit `.env`):
   ```bash
   cp .env.example .env
   ```
   Replace `change_me_local_password` in `.env` with a strong password. On Linux/macOS:
   ```bash
   sed -i "s/change_me_local_password/$(openssl rand -hex 24)/g" .env
   chmod 600 .env
   ```
2. **Start all 3 containers (`db`, `backend`, `frontend`):**
   ```bash
   docker compose up -d --build
   ```
3. **Run database migrations:**
   ```bash
   docker compose exec backend alembic upgrade head
   ```
4. **Seed sample data** (safe to run more than once):
   ```bash
   docker compose exec backend python seed.py
   ```
5. **Open the app:**
   - Web UI: `http://localhost:3000`
   - Swagger API docs (localhost only): `http://127.0.0.1:8000/docs`
   - PostgreSQL port `5432` is intentionally **not** exposed to the host or network.

## Run Backend Tests (Pytest)
Tests automatically create and migrate an isolated `project_task_manager_test` database and never modify your seeded data:
```bash
docker compose exec backend pytest -v
```

## Deploy to the Nutanix Ubuntu VM
On the VM (inside the cloned `project-task-manager` directory, with `.env` already created):
```bash
git pull origin main
docker compose up -d --build
docker compose exec backend alembic upgrade head
docker compose exec backend python seed.py
docker compose ps
```
To open Swagger privately from your laptop without exposing port `8000`:
```bash
ssh -L 8000:127.0.0.1:8000 <vm-user>@<vm-ip>
```
Then visit `http://127.0.0.1:8000/docs`. The web UI runs on port `3000` (`http://<vm-ip>:3000`, or also forwarded over SSH with `-L 3000:127.0.0.1:3000`).

## Screenshots to Capture for Submission
1. **Dashboard (`/`)** showing totals, status counts, overdue count, and tasks per employee (including `Unassigned`).
2. **Projects (`/projects`)** showing the create form and list of projects (including the empty `Quarterly Security Audit` project).
3. **Project Detail (`/projects/1`)** showing the task table, inline status/assignee dropdowns, and an **`Overdue`** label.
4. **Project Detail with filters applied** (e.g. searching `"api"`, filtering by status/assignee, or sorting by priority).
5. **Empty Project (`/projects/3`)** showing the `"No tasks yet"` empty state.
6. **Employees (`/employees`)** showing the add form and team directory.
7. **Swagger UI (`/docs`)** showing the grouped API endpoints under `/api`.
8. **Pytest output** showing all 24 tests passing.

## Assessment Requirements Checklist
- [x] Create a project and view the list of projects (`/projects`, `POST/GET /api/projects`)
- [x] Open a project to see its details and tasks (`/projects/[id]`, `GET /api/projects/{id}`, `GET /api/projects/{id}/tasks`)
- [x] Update or delete a project (`PATCH/DELETE /api/projects/{id}`, cascade delete with confirmation)
- [x] Create tasks under a project and assign them to an employee (`POST /api/tasks`)
- [x] Update task details and change status: `Todo`, `In Progress`, or `Completed` (`PATCH /api/tasks/{id}`)
- [x] View tasks belonging to a particular project (`/projects/[id]`, `GET /api/projects/{id}/tasks`)
- [x] Filter tasks by status or assigned employee (plus `unassigned=true`)
- [x] Search by task name or keyword (`title` and `description`)
- [x] Sort tasks by creation date, priority (`Low`/`Medium`/`High`), or due date (`NULLS LAST`)
- [x] Dashboard: total projects, total tasks, completed, pending (`Todo`), in-progress, overdue count, and distribution across employees (including `0`-task employees and `Unassigned`)
- [x] Organized modular OOP structure (`core`, `models`, `schemas`, `repositories` with `BaseRepository`, `services`, `api/routes`)
- [x] Database constraints, foreign keys (`CASCADE` / `SET NULL`), unique email, indexes, and Alembic migrations
- [x] Input validation and clear `404`, `409`, and `422` errors (plus loading, empty, and error states on every UI screen)
- [x] Pytest tests covering main flows and edge cases (empty DB, empty project, overdue rules, cascade delete, `SET NULL`, combined filters)
- [x] Git repository with clear phase-by-phase commits and no secrets committed
- [x] README with setup, configuration, architecture, ER diagram, API reference, and screenshot list

## Author
- **Wasim** ([@wasimakrm01444-afk](https://github.com/wasimakrm01444-afk))
