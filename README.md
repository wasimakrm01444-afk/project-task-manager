# Project & Task Manager

A small internal Project & Task Management web application built for a Junior Engineering Assessment. Team members sign in with an employee username and password to manage employees, organize projects, track tasks, search/filter/sort tasks, and view a live summary dashboard.

> **Authentication & Roles:** Cookie-based login using `bcrypt` password hashing and signed `PyJWT` tokens stored in an `HttpOnly` cookie (expires after 8 hours). Two access levels: **Admin** (created via `create_admin.py`) and **Employee**. No self-sign-up or password reset.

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
│   │   │   ├── deps.py              # get_current_user & require_admin auth guards
│   │   │   └── routes/              # auth, dashboard, employees, progress, projects, tasks
│   │   ├── core/                    # Config, DB session, IST dates, exceptions, mailer, security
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
│   ├── create_admin.py              # Safe, repeatable script creating user "admin"
│   └── seed.py                      # Safe, repeatable (idempotent) sample data script
├── frontend/
│   ├── app/
│   │   ├── login/page.js            # Sign-in page (/login)
│   │   ├── change-password/page.js  # Change password page (/change-password)
│   │   ├── notifications/page.js    # User notification history (/notifications)
│   │   ├── companies/page.js        # Super Admin company management (/companies)
│   │   ├── page.js                  # Admin dashboard / My dashboard (/)
│   │   ├── projects/page.js         # Projects list & create (/projects)
│   │   ├── projects/[id]/page.js    # Project detail & task table (/projects/[id])
│   │   ├── projects/[id]/board/page.js # Per-project Kanban board (/projects/[id]/board)
│   │   ├── projects/[id]/issues/page.js # Per-project issue tracker (/projects/[id]/issues)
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
        bool is_admin "NOT NULL DEFAULT false"
        varchar(255) password_hash "NOT NULL (bcrypt)"
        bool must_change_password "NOT NULL DEFAULT false"
        int token_version "NOT NULL DEFAULT 0"
        timestamptz created_at "NOT NULL"
    }

    projects {
        int id PK
        int company_id FK "NOT NULL, INDEX, ON DELETE RESTRICT"
        varchar(150) name "NOT NULL"
        text description "NOT NULL"
        timestamptz archived_at "NULL, INDEX"
        int archived_by FK "NULL, INDEX, ON DELETE SET NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
    }

    tasks {
        int id PK
        int project_id FK "NOT NULL, INDEX, ON DELETE CASCADE"
        int assigned_to FK "NULL, INDEX, ON DELETE SET NULL"
        varchar(200) title "NOT NULL"
        text description "NOT NULL (defaults to empty string in API)"
        task_status status "Todo | In Progress | Review | Completed, INDEX"
        task_priority priority "Low | Medium | High"
        int position "NOT NULL DEFAULT 0 (board order per project + status)"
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
| `ADMIN_PASSWORD` | Password (min 8 chars) used by `backend/create_admin.py` to create user `admin` |
| `COOKIE_SECURE` | `false` for local HTTP / SSH tunnel; set `true` behind HTTPS |
| `SMTP_HOST` | Optional Gmail SMTP host (`smtp.gmail.com`) for overdue reminders |
| `SMTP_PORT` | Optional SMTP port (`587`, STARTTLS) |
| `SMTP_USER` | Optional sender email address (never commit real email/password) |
| `SMTP_PASSWORD` | Optional Gmail App Password (app still works without email settings) |
| `BACKEND_INTERNAL_URL` | Next.js rewrite target (`http://backend:8000`) |

## API Reference
Swagger UI is available at `http://127.0.0.1:8000/docs` (localhost only; use an SSH tunnel on the VM).

### Roles & Permissions
- **Admin** (`username: admin`, created by `docker compose exec backend python create_admin.py` using `ADMIN_PASSWORD`):
  - Sees **Admin dashboard** (`GET /api/dashboard`), **Progress** (`GET /api/progress`), **Projects**, and **Employees**.
  - Full access to create, edit, and delete projects and tasks, assign tasks (to non-admin employees only), add employees, view full employee directory, and send reminders/alerts.
  - Excluded from assignee lists, Dashboard workload table, and Progress breakdown.
- **Employee** (`is_admin = false`):
  - Sees **My dashboard** (`GET /api/dashboard/me`), showing only their own assigned tasks (overdue first, with status change).
  - Can view **Projects** and **Tasks** (read-only except changing the **`status`** of tasks assigned to them).
  - Does **not** see the **Employees** or **Progress** pages; receives **`403 Forbidden`** on the team dashboard (`GET /api/dashboard`), Progress (`GET /api/progress`), and all admin-only actions.
  - Receives only `{ id, name, role }` from `GET /api/employees` (no emails or usernames).
  - No API endpoint can set `is_admin`.

### Auth
| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/api/auth/login` | Sign in with `username` and `password`. Sets `HttpOnly` JWT cookie (`access_token`, 8-hour expiry). Returns `401` on invalid credentials. |
| `POST` | `/api/auth/logout` | Clears the `access_token` cookie. |
| `GET` | `/api/auth/me` | Returns the logged-in employee including `must_change_password` (`401` if not signed in). |
| `POST` | `/api/auth/change-password` | Change password for any logged-in user (`current_password`, `new_password`, `confirm_password`, min 8 chars). Clears `must_change_password`, increments `token_version` to end old sessions, and issues a fresh cookie. |

> All endpoints below require a valid session cookie and return **`401 Unauthorized`** without one.

### Notifications
All notification endpoints scope strictly to the signed-in user (`get_current_user`); user IDs are never taken from the request.

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/notifications` | Paginated notification history (`unread_only`, `page`, `page_size`). Returns `{ items, total, unread_count, page, page_size, total_pages }`. |
| `GET` | `/api/notifications/unread-count` | Returns `{ unread_count }` for the top-bar bell badge. |
| `PATCH` | `/api/notifications/{notification_id}/read` | Mark one notification as read (`404` if missing or owned by another user). |
| `POST` | `/api/notifications/read-all` | Mark all unread notifications for the signed-in user as read. |

> Task assignment, reassignment, and status changes create notifications in the **same transaction**, only when a value actually changes, never for the actor, and only within the same company. Reusable `NotificationService` helpers are prepared for future Issues and Comments modules.

### Dashboard
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/dashboard` | **Admin login required (`403` for employees).** Returns team `total_projects`, `total_tasks`, `status_counts` (`todo`, `in_progress`, `review`, `completed`), `overdue_tasks`, and `tasks_per_employee` (excluding admin accounts, including zero-task employees and `Unassigned`). |
| `GET` | `/api/dashboard/me` | Returns only the logged-in employee's task counts (`total_tasks`, `status_counts`, `overdue_tasks`, `due_soon_tasks`) and task list (overdue first). Uses the session user ID only. |

### Progress
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/progress` | **Admin login required (`403` for employees).** Returns tasks created and completed for the last 8 weeks and last 6 months (`Asia/Kolkata`), `status_counts` (`todo`, `in_progress`, `review`, `completed`) for the SVG pie chart, and per-person totals including `review` (excluding admin accounts, including zero-task employees and `Unassigned`). |

### Employees
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/employees` | **Admin:** lists non-admin employees with `username`, `email`, `overdue_count`, and `due_soon_count` (within 2 days, not Completed). **Employee:** returns only `{ id, name, role }` (no emails, usernames, or alert counts). Never returns `password_hash`. |
| `GET` | `/api/employees/{employee_id}` | **Admin only (`403` for employees).** Get one employee (`404` if missing). |
| `POST` | `/api/employees` | **Admin only (`403` for employees).** Create employee with `name`, unique `username`, unique `email`, `role`, and `password` (min 8 chars, bcrypt-hashed). No API can set `is_admin`. Returns `201`, `409` duplicate username/email, `422` validation error. |
| `POST` | `/api/employees/{employee_id}/alert` | **Admin only (`403` for employees).** Email the employee (recipient read from DB) with a required custom message (max 500 chars) and their overdue + due-within-2-days tasks via Gmail SMTP (`STARTTLS`). Returns `404` missing employee, `422` invalid message or no alertable tasks, `503` SMTP not configured, `502` mail send failure. |
| `POST` | `/api/employees/{employee_id}/reset-password` | **Admin only (`403` for employees).** Generates a random temporary password (returned once with `Cache-Control: no-store`, never logged), sets `must_change_password = true`, and increments `token_version` to end all existing sessions. Until changed, all app endpoints return `403`. |

### Projects
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/projects` | List active projects (`?archived=true` lists archived projects). |
| `GET` | `/api/projects/{project_id}` | Get project details including `is_archived`, `archived_at`, `archived_by`, `archived_by_name` (`404` if missing or other company). |
| `POST` | `/api/projects` | **Admin only (`403` for employees).** Create project (`201`, `422` blank). |
| `PATCH` | `/api/projects/{project_id}` | **Admin only (`403` for employees).** Partially update project (`200`, `404`, `409` if archived, `422`). |
| `POST` | `/api/projects/{project_id}/archive` | **Admin only (`403` for employees).** Archive a project in own company (Super Admin: any), recording `archived_at` and `archived_by`. Never deletes data (`404` missing/other company, `409` already archived). |
| `POST` | `/api/projects/{project_id}/restore` | **Admin only (`403` for employees).** Restore an archived project in own company (Super Admin: any), clearing `archived_at` and `archived_by` (`404` missing/other company, `409` not archived). |
| `GET` | `/api/projects/{project_id}/members` | List project members (backfilled from task assignees; assigning a task adds the member automatically). |
| `POST` | `/api/projects/{project_id}/members` | **Admin only.** Add a same-company non-admin employee to a project (`201`, `404`, `409` duplicate or archived). |
| `DELETE` | `/api/projects/{project_id}/members/{employee_id}` | **Admin only.** Remove a member from a project (`204`, `404`, `409` archived). |
| `GET` | `/api/projects/{project_id}/attachments` | List project/task attachments (`?task_id=` optional). Shows name, MIME type, size, uploader, and date. |
| `POST` | `/api/projects/{project_id}/attachments` | **Members & company admins.** Upload PNG, JPEG, GIF, WEBP, or PDF (max 10 MB; verified by magic bytes; stored in `uploads_data` Docker volume under random UUID keys). Returns `403` non-member, `404` other company, `409` archived, `413` >10 MB, `422` invalid file bytes. |
| `GET` | `/api/attachments/{attachment_id}/download` | **Members & company admins** (checked on every request). Streams file with `X-Content-Type-Options: nosniff` (`?inline=true` for image preview). |
| `DELETE` | `/api/attachments/{attachment_id}` | **Uploader or company admin.** Delete attachment metadata and stored file (`204`, `403`, `404`, `409` archived). |
| `DELETE` | `/api/projects/{project_id}` | **Admin only (`403` for employees).** Delete an active project (`204`, `404`, `409` if archived). |
| `GET` | `/api/projects/{project_id}/tasks` | List tasks for a project, including read-only tasks when viewing an archived project (`404` if missing; `[]` if no tasks). Supports filter/search/sort params below. |

### Project Archive Rules
- Archived projects are hidden from the active Projects list (`GET /api/projects`) and shown under **Archived** (`GET /api/projects?archived=true`) with `archived_at` and `archived_by_name`.
- No new tasks can be created in an archived project, and existing tasks (plus the project itself) are strictly read-only: creating, editing, moving, deleting, or sending reminders returns **`409 Conflict`**.
- Tasks in archived projects are excluded from admin/employee dashboards, Progress reports, employee overdue/due-soon alerts, and global `GET /api/tasks` lists until restored.
- Restoring clears `archived_at`/`archived_by` and makes all tasks active and visible again. No data is deleted when archiving.

### Attachments & Project Members
- `project_members` is backfilled from existing task assignees, and assigning/reassigning a task automatically adds that employee as a project member.
- Only project members and company admins (or Super Admin) can upload and download attachments; non-members receive `403`, other companies receive `404`.
- Files are validated by real magic bytes (PNG, JPEG, GIF, WEBP, PDF) and capped at **10 MB**, stored in the `uploads_data` Docker volume under random UUID keys.
- Only the uploader or a company admin can delete an attachment. Archived projects are read-only (`409`).

### Issues (`/projects/[id]/issues`)
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/projects/{project_id}/issues` | List issues for a project (optional `?status=`, `?severity=`). |
| `POST` | `/api/projects/{project_id}/issues` | **Members & company admins.** Raise an issue (optionally linked to a task in the same project). |
| `GET` | `/api/issues/{issue_id}` | Issue detail including comments and activity history (`404` other company). |
| `PATCH` | `/api/issues/{issue_id}` | **Admin:** assign (`assigned_to`) or edit details. **Assignee or admin:** change status (`Open`, `In Progress`, `Resolved`, `Closed`). Reopening from `Resolved`/`Closed` requires reporter or admin. |
| `POST` | `/api/issues/{issue_id}/reopen` | **Reporter or admin.** Reopen a `Resolved` or `Closed` issue back to `Open` (`409` if already active or archived). |
| `POST` | `/api/issues/{issue_id}/comments` | **Members & company admins.** Post a comment; `@username` mentions notify matching same-company employees. |

> Notifications are created in the same transaction on issue raised, assigned, status changed/reopened, and `@username` mention (never for the actor, never across companies). Archived projects are read-only (`409`).

### Branding, Search & Manager Views
- **Company branding:** `PATCH /api/companies/{id}/branding` (`#RRGGBB` hex validated), `POST /api/companies/{id}/logo` (PNG, JPEG, WEBP up to 2 MB, verified by magic bytes), `GET /api/companies/{id}/logo`, `DELETE /api/companies/{id}/logo`. Super Admin manages any company; Company Admin manages their own (`404` other company, `403` employee). Sidebar shows logo and brand color with automatic readable contrast text.
- **Light & dark mode:** Sidebar toggle persisted in `localStorage`.
- **Global search (`Ctrl+K`):** `GET /api/search?q=...` searches projects, tasks, and issues within the caller's company scope (Super Admin: all).
- **Project health & progress:** Computed dynamically on `GET /api/projects` and `GET /api/projects/{id}` — `Delayed` if >25% of open tasks are overdue, `At risk` if any open task is overdue, otherwise `On track`.
- **Workload board (`/workload`):** Admin-only (`GET /api/workload`) showing open tasks per employee and `Unassigned`; drag-and-drop reassigns via `PATCH /api/tasks/{id}` with notifications.
- **Calendar (`/calendar`):** `GET /api/calendar?month=YYYY-MM` shows active tasks by due date; employees see only their own.
- **Clickable dashboard/charts, task side panel, move undo:** Dashboard cards, employee rows, and Progress pie legend link to `/tasks?...` (with `?overdue=true` filter). Clicking a task title opens the side panel with inline editing and task attachments. Moving a task shows an Undo toast.

### Tasks
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/tasks` | List all tasks across projects (also accepts `project_id`). Supports filter/search/sort params below. |
| `POST` | `/api/tasks` | **Admin only (`403` for employees).** Create task (`201`, `404` missing project/employee, `422` blank title, `null` description, invalid enum, past `due_date`, or assigning to an admin). |
| `GET` | `/api/tasks/{task_id}` | Get one task including calculated `is_overdue` (`404` if missing). |
| `PATCH` | `/api/tasks/{task_id}` | Partial update. **Admin:** edit details, change status, assign/reassign/unassign (`assigned_to: null`), update due date (assigning to an admin returns `422`). **Employee:** can only change `status` of tasks assigned to them (`403` otherwise). |
| `PATCH` | `/api/tasks/{task_id}/move` | Atomic Kanban move & reorder (`status`, plus optional `position`, `before_task_id`, or `after_task_id`) in one transaction. Supports filtered reordering without disturbing hidden tasks. Reordering alone sends no notifications and keeps `completed_at`. **Admin:** any task in own company. **Employee:** own assigned tasks only (`403` otherwise; other company returns `404`). |
| `DELETE` | `/api/tasks/{task_id}` | **Admin only (`403` for employees).** Delete task (`204`, `404`). |
| `POST` | `/api/tasks/{task_id}/remind` | **Admin only (`403` for employees).** Send an overdue email reminder via Gmail SMTP (`STARTTLS`) to the assignee stored in the database. Returns `404` missing task, `422` not overdue or unassigned, `503` SMTP not configured, `502` mail send failure. |

**Query parameters on `GET /api/tasks` and `GET /api/projects/{project_id}/tasks`** (combinable):
- `status`: `Todo` (displayed as `To Do`), `In Progress`, `Review`, or `Completed`
- `priority`: `Low`, `Medium`, or `High`
- `assigned_to`: employee ID (`int`)
- `unassigned`: `true` for unassigned tasks (cannot be combined with `assigned_to` -> `422`)
- `search`: case-insensitive keyword search across `title` and `description` (`%`, `_`, `\` escaped)
- `sort_by`: `created_at` (default), `priority` (`Low=1`, `Medium=2`, `High=3`), `due_date` (`NULL` last), or `position` (Kanban board order)
- `sort_order`: `asc` or `desc` (defaults to `asc` for `due_date` and `position`, `desc` for `created_at` and `priority`)

### Kanban Board (`/projects/[id]/board`)
- Four columns: **To Do** (stored as `"Todo"`), **In Progress**, **Review** (not counted as Completed for overdue/progress rules), and **Completed**.
- Native browser drag-and-drop between columns and within a column (zero extra libraries), plus a status dropdown on every movable card for phones.
- Filters by **Assignee** (including Unassigned) and **Priority** while keeping full-column task positions accurate via `before_task_id` / `after_task_id` anchors.
- Failed moves revert the card immediately and display the error message.

## Run Locally with Docker Compose
1. Create `.env` from `.env.example` and replace all placeholder values:
   - `POSTGRES_PASSWORD` (in both `POSTGRES_PASSWORD` and `DATABASE_URL`)
   - `SECRET_KEY` (long random string)
   - `DEMO_USER_PASSWORD` (at least 8 characters)
   - `ADMIN_PASSWORD` (at least 8 characters, used by `create_admin.py`)
   - Optional: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` (for email reminders/alerts)
   - Keep `COOKIE_SECURE=false` for local HTTP.
2. Build and start all 3 containers:
   ```bash
   docker compose up -d --build
   ```
3. Run database migrations:
   ```bash
   docker compose exec backend alembic upgrade head
   ```
4. Seed sample data and create the admin account (both safe to run more than once):
   ```bash
   docker compose exec backend python seed.py
   docker compose exec backend python create_admin.py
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
1. Ensure `.env` exists (`cp .env.example .env`) with strong values for `POSTGRES_PASSWORD`, `SECRET_KEY`, `DEMO_USER_PASSWORD` (at least 8 characters), and `ADMIN_PASSWORD` (at least 8 characters), plus optional `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, and `SMTP_PASSWORD` if using email alerts/reminders. Lock permissions with `chmod 600 .env`.
2. Pull the latest code, rebuild, migrate, seed, and create the admin account:
   ```bash
   git pull origin main
   docker compose up -d --build
   docker compose exec backend alembic upgrade head
   docker compose exec backend python seed.py
   docker compose exec backend python create_admin.py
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
- [x] Cookie-based login with Admin and Employee roles (no self-sign-up or password reset)
- [x] Clean modular OOP architecture, Alembic migrations, input validation, `401`/`403`/`404`/`409`/`422` errors, and UI loading/empty/error states
- [x] Pytest test suite covering main flows and edge cases (empty DB, empty project, overdue rules, cascade delete, `SET NULL`, auth `401`, combined filters)
- [x] Git repository with clear commits, no secrets committed, screenshots, ER diagram, API docs, and README

## Author
- **Wasim** ([@wasimakrm01444-afk](https://github.com/wasimakrm01444-afk))
