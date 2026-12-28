# Project & Task Manager

A small internal Project & Task Management web application built for a Junior Engineering Assessment. Team members sign in with an employee username and password to manage employees, organize projects, track tasks, search/filter/sort tasks, and view a live summary dashboard.

> **Authentication:** Simple cookie-based login using `bcrypt` password hashing and signed `PyJWT` tokens stored in an `HttpOnly` cookie (expires after 8 hours). No roles, sign-up, or password reset.

## Screenshots

### Login Page
![Login page](docs/screenshots/login.png)
*Simple employee sign-in screen backed by `POST /api/auth/login` and an `HttpOnly` session cookie.*

### Dashboard
![Dashboard page](docs/screenshots/dashboard.png)
*Shows total projects, total tasks, status counts (Todo, In Progress, Completed), overdue count, and tasks per employee (including employees with zero tasks and Unassigned).*

### Projects List & Create
![Projects page](docs/screenshots/projects.png)
*Create new projects and open any project to view or manage its tasks.*

### Project Detail & Task Management
![Project tasks page](docs/screenshots/projecttask.png)
*Edit or delete a project, add/edit/delete tasks, update status and assignee inline, see overdue indicators, and combine search, status filter, assignee filter, and sorting.*

### Employees Directory & Create
![Employees page](docs/screenshots/employees.png)
*List employees and add new accounts with a unique username, unique email, role, and password (minimum 8 characters).*

### Swagger API Docs
![Swagger API documentation](docs/screenshots/swagger.png)
*Auto-generated FastAPI OpenAPI documentation grouped by Auth, Dashboard, Employees, Projects, and Tasks.*

## Tech Stack
| Layer | Technology |
| --- | --- |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic 2, bcrypt, PyJWT |
| Database | PostgreSQL 16 |
| Frontend | Next.js 15 (App Router), React 19, CSS Modules (no UI libraries) |
| Testing | Pytest + HTTPX (isolated `project_task_manager_test` database) |
| Containers | Docker & Docker Compose |
| Hosting | Ubuntu VM on Nutanix |

## Application Structure
```text
project-task-manager/
├── docs/
│   ├── PLAN.md                      # Concise architecture and design note
│   └── screenshots/                 # Application screenshots shown above
├── backend/
│   ├── alembic/                     # Database migrations (Alembic)
│   │   ├── env.py
│   │   └── versions/
│   ├── app/
│   │   ├── api/
│   │   │   ├── deps.py              # get_current_user cookie auth guard
│   │   │   └── routes/              # auth, dashboard, employees, projects, tasks
│   │   ├── core/                    # Config, DB session, IST dates, exceptions, security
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
│   │   ├── login/page.js            # Sign-in page (/login)
│   │   ├── page.js                  # Dashboard (/)
│   │   ├── projects/page.js         # Projects list & create (/projects)
│   │   ├── projects/[id]/page.js    # Project detail & task table (/projects/[id])
│   │   ├── progress/page.js         # Weekly/Monthly progress charts (/progress)
│   │   ├── employees/page.js        # Employees list & add (/employees)
│   │   ├── layout.js                # Shared root layout using AuthShell
│   │   └── globals.css              # Base palette, layout, table, and form styles
│   ├── components/                  # AuthShell, Navbar, StateMessage, Badge (+ CSS Modules)
│   ├── lib/api.js                   # Shared fetch helper calling /api with credentials
│   ├── next.config.mjs              # Rewrites /api/:path* -> backend:8000/api/:path*
│   └── Dockerfile
├── docker-compose.yml               # Runs db, backend, and frontend
├── .env.example                     # Environment variable template (placeholders only)
├── .gitignore
├── AGENTS.md                        # Short repository guidelines
└── README.md
```

## Database Design (ER Diagram)
```mermaid
erDiagram
    employees ||--o{ tasks : "assigned_to (SET NULL)"
    projects ||--o{ tasks : "project_id (CASCADE)"
    tasks ||--o{ task_activities : "task_id (CASCADE)"

    employees {
        int id PK
        varchar(120) name "NOT NULL"
        varchar(60) username "NOT NULL, UNIQUE"
        varchar(255) email "NOT NULL, UNIQUE"
        varchar(100) role "NOT NULL"
        varchar(255) password_hash "NOT NULL (bcrypt)"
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
        timestamptz completed_at "NULL (set on Completed, cleared if reopened)"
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

**Notes:**
- `is_overdue` is calculated at read time (`due_date < today` in `Asia/Kolkata` and `status != "Completed"`), never stored.
- A new or changed `due_date` cannot be in the past (`Asia/Kolkata`). Already overdue tasks can still be edited as long as `due_date` stays unchanged.
- Task `description` is optional in the API (omitted saves `""`; explicit `null` returns `422`).
- Deleting a project cascades to its tasks (`ON DELETE CASCADE`); deleting an employee keeps tasks with `assigned_to = NULL` (`ON DELETE SET NULL`).
- The `task_activities` table exists from the initial migration; runtime activity logging is not implemented.

## Demo Usernames
After running `alembic upgrade head` and `python seed.py`, the 4 sample employees share the password you configure in `.env` under `DEMO_USER_PASSWORD` (no password is stored in code or Git):

| Name | Username | Email | Role |
| --- | --- | --- | --- |
| Aarav Sharma | `aarav` | `aarav.sharma@example.com` | Backend Developer |
| Priya Nair | `priya` | `priya.nair@example.com` | Frontend Developer |
| Rohan Verma | `rohan` | `rohan.verma@example.com` | QA Engineer |
| Meera Iyer | `meera` | `meera.iyer@example.com` | DevOps Engineer |

## Environment Variables (`.env`)
Copy `.env.example` to `.env` and replace the placeholder values. Never commit `.env`.

| Variable | Purpose |
| --- | --- |
| `POSTGRES_DB` | PostgreSQL database name |
| `POSTGRES_USER` | PostgreSQL username |
| `POSTGRES_PASSWORD` | PostgreSQL password (placeholder in `.env.example`) |
| `POSTGRES_HOST` | Database host (`db` inside Docker Compose) |
| `POSTGRES_PORT` | Database port (`5432`) |
| `DATABASE_URL` | SQLAlchemy PostgreSQL connection URL |
| `TIMEZONE` | App timezone for due-date/overdue checks (`Asia/Kolkata`) |
| `BACKEND_HOST` | Backend bind host (`0.0.0.0`) |
| `BACKEND_PORT` | Backend port (`8000`) |
| `SECRET_KEY` | Random secret used to sign JWT session cookies |
| `DEMO_USER_PASSWORD` | Password (min 8 chars) assigned to the 4 seeded employees |
| `COOKIE_SECURE` | `false` for local HTTP / SSH tunnel; set `true` behind HTTPS |
| `SMTP_HOST` | Optional Gmail SMTP host (`smtp.gmail.com`) for overdue reminders |
| `SMTP_PORT` | Optional SMTP port (`587`, STARTTLS) |
| `SMTP_USER` | Optional sender email address (never commit real email/password) |
| `SMTP_PASSWORD` | Optional Gmail App Password (app still works without email settings) |
| `BACKEND_INTERNAL_URL` | Next.js rewrite target (`http://backend:8000`) |

## API Reference
Swagger UI is available at `http://127.0.0.1:8000/docs` (localhost only; use an SSH tunnel on the VM).

### Auth
| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/api/auth/login` | Sign in with `username` and `password`. Sets `HttpOnly` JWT cookie (`access_token`, 8-hour expiry). Returns `401` on invalid credentials. |
| `POST` | `/api/auth/logout` | Clears the `access_token` cookie. |
| `GET` | `/api/auth/me` | Returns the logged-in employee (`401` if not signed in). |

> All endpoints below require a valid session cookie and return **`401 Unauthorized`** without one.

### Dashboard
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/dashboard` | Returns `total_projects`, `total_tasks`, `status_counts` (`todo`, `in_progress`, `completed`), `overdue_tasks`, and `tasks_per_employee` (including zero-task employees and `Unassigned`). |

### Progress
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/progress` | Returns tasks created and completed for the last 8 weeks and last 6 months (`Asia/Kolkata`), `status_counts` (`todo`, `in_progress`, `completed`) for the SVG pie chart, and per-person totals (`total`, `completed`, `in_progress`, `todo`, `overdue`, including zero-task employees and `Unassigned`). |

### Employees
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/employees` | List all employees including dynamic `overdue_count` and `due_soon_count` (within 2 days, not Completed). Never returns `password_hash`. |
| `GET` | `/api/employees/{employee_id}` | Get one employee (`404` if missing). |
| `POST` | `/api/employees` | Create employee with `name`, unique `username`, unique `email`, `role`, and `password` (min 8 chars, bcrypt-hashed). Returns `201`, `409` duplicate username/email, `422` validation error. |
| `POST` | `/api/employees/{employee_id}/alert` | Email the employee (recipient read from DB) with a required custom message (max 500 chars) and their overdue + due-within-2-days tasks via Gmail SMTP (`STARTTLS`). Returns `404` missing employee, `422` invalid message or no alertable tasks, `503` SMTP not configured, `502` mail send failure. |

### Projects
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/projects` | List all projects. |
| `GET` | `/api/projects/{project_id}` | Get project details (`404` if missing). |
| `POST` | `/api/projects` | Create project (`201`, `422` blank). |
| `PATCH` | `/api/projects/{project_id}` | Partially update project (`200`, `404`, `422`). |
| `DELETE` | `/api/projects/{project_id}` | Delete project and cascade delete its tasks (`204`, `404`). |
| `GET` | `/api/projects/{project_id}/tasks` | List tasks for a project (`404` if missing; `[]` if no tasks). Supports filter/search/sort params below. |

### Tasks
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/tasks` | List all tasks across projects (also accepts `project_id`). Supports filter/search/sort params below. |
| `POST` | `/api/tasks` | Create task (`201`, `404` missing project/employee, `422` blank title, `null` description, invalid enum, or past `due_date`). |
| `GET` | `/api/tasks/{task_id}` | Get one task including calculated `is_overdue` (`404` if missing). |
| `PATCH` | `/api/tasks/{task_id}` | Partial update: edit details, change status, assign/reassign/unassign (`assigned_to: null`), update due date (`200`, `404`, `422`). |
| `DELETE` | `/api/tasks/{task_id}` | Delete task (`204`, `404`). |
| `POST` | `/api/tasks/{task_id}/remind` | Send an overdue email reminder via Gmail SMTP (`STARTTLS`) to the assignee stored in the database. Requires login; returns `404` missing task, `422` not overdue or unassigned, `503` SMTP not configured, `502` mail send failure. |

**Query parameters on `GET /api/tasks` and `GET /api/projects/{project_id}/tasks`** (combinable):
- `status`: `Todo`, `In Progress`, or `Completed`
- `assigned_to`: employee ID (`int`)
- `unassigned`: `true` for unassigned tasks (cannot be combined with `assigned_to` -> `422`)
- `search`: case-insensitive keyword search across `title` and `description` (`%`, `_`, `\` escaped)
- `sort_by`: `created_at` (default), `priority` (`Low=1`, `Medium=2`, `High=3`), or `due_date` (`NULL` last)
- `sort_order`: `asc` or `desc` (defaults to `asc` for `due_date`, `desc` for `created_at` and `priority`)

## Run Locally with Docker Compose
1. Create `.env` from `.env.example` and replace all placeholder values:
   - `POSTGRES_PASSWORD` (in both `POSTGRES_PASSWORD` and `DATABASE_URL`)
   - `SECRET_KEY` (long random string)
   - `DEMO_USER_PASSWORD` (at least 8 characters)
   - Keep `COOKIE_SECURE=false` for local HTTP.
2. Build and start all 3 containers:
   ```bash
   docker compose up -d --build
   ```
3. Run database migrations:
   ```bash
   docker compose exec backend alembic upgrade head
   ```
4. Seed sample data (safe to run more than once):
   ```bash
   docker compose exec backend python seed.py
   ```
5. Open:
   - Web UI: `http://localhost:3000` (redirects to `/login`)
   - Swagger API docs (localhost only): `http://127.0.0.1:8000/docs`
   - PostgreSQL port `5432` is intentionally not exposed.

## Run Tests
Tests run against an isolated `project_task_manager_test` database and never modify your main database:
```bash
docker compose exec backend pytest -v
```

## Deploy to the Nutanix Ubuntu VM
Inside the cloned `project-task-manager` directory on the VM:
1. Ensure `.env` exists (`cp .env.example .env`) with strong values for `POSTGRES_PASSWORD`, `SECRET_KEY`, and `DEMO_USER_PASSWORD` (at least 8 characters), and lock permissions with `chmod 600 .env`.
2. Pull the latest code, rebuild, migrate, and seed:
   ```bash
   git pull origin main
   docker compose up -d --build
   docker compose exec backend alembic upgrade head
   docker compose exec backend python seed.py
   docker compose ps
   ```
3. Access Swagger securely from your laptop without exposing port `8000`:
   ```bash
   ssh -L 8000:127.0.0.1:8000 <vm-user>@<vm-ip>
   ```
   Then open `http://127.0.0.1:8000/docs`. The web UI is served on port `3000` (or forward it too with `-L 3000:127.0.0.1:3000`).

## Assessment Requirements Checklist
- [x] Create and list projects
- [x] Open a project to see its details and tasks
- [x] Update or delete a project (with confirmation and cascade delete)
- [x] Create tasks under a project and assign them to an employee
- [x] Update task details and change status (`Todo`, `In Progress`, `Completed`)
- [x] View tasks belonging to a project
- [x] Filter tasks by status or assigned employee (plus `unassigned=true`)
- [x] Search tasks by title or description keyword
- [x] Sort tasks by creation date, priority, or due date
- [x] Dashboard with total projects, total tasks, Todo/In Progress/Completed counts, overdue count, and tasks per employee (including zero-task employees and `Unassigned`)
- [x] Simple cookie-based employee login (no roles, sign-up, or password reset)
- [x] Clean modular OOP architecture, Alembic migrations, input validation, `401`/`404`/`409`/`422` errors, and UI loading/empty/error states
- [x] Pytest test suite covering main flows and edge cases (empty DB, empty project, overdue rules, cascade delete, `SET NULL`, auth `401`, combined filters)
- [x] Git repository with clear commits, no secrets committed, screenshots, ER diagram, API docs, and README

## Author
- **Wasim** ([@wasimakrm01444-afk](https://github.com/wasimakrm01444-afk))
