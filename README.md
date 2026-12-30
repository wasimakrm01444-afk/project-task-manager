# Project & Task Manager

An internal multi-company Project & Task Management web application built with FastAPI, PostgreSQL, Next.js (App Router), and Docker Compose.

> **Authentication & Roles:** Cookie-based login using `bcrypt` password hashing and signed `PyJWT` tokens stored in an `HttpOnly` cookie (`SameSite=Lax`, 8-hour expiry). Three access levels enforced on the backend: **Super Admin**, **Company Admin**, and **Employee**. Supports logged-in **password change** and **admin-initiated password reset** (`must_change_password` + session revocation via `token_version`). No self-sign-up or email forgot-password flow.

## Screenshots (Outdated)
> **Note:** All 6 screenshots below were captured at commit `a5eec00` (2026-12-28) before multi-company scoping, left sidebar navigation, purple/magenta theme, dark mode, Modules A–E, and manager views were added. They need to be retaken.

| File | Status | Reason Outdated |
| --- | --- | --- |
| `docs/screenshots/login.png` | Outdated | Pre-dates split white + purple/magenta gradient login layout |
| `docs/screenshots/dashboard.png` | Outdated | Pre-dates sidebar, `Review` column, clickable cards, personal Kanban board, branding, and dark mode |
| `docs/screenshots/projects.png` | Outdated | Pre-dates Active/Archived tabs, company column/filter, health badges, and progress bars |
| `docs/screenshots/projecttask.png` | Outdated | Pre-dates List/Board/Issues tabs, `Review` status, archive banner, Project Members, Bench staffing, and Attachments |
| `docs/screenshots/employees.png` | Outdated | Pre-dates Company column/filter, alerts, password reset controls, sidebar, and theme |
| `docs/screenshots/swagger.png` | Outdated | Missing `Companies`, `Notifications`, `Search`, `Manager Views`, `Members & Attachments`, `Issues`, and new task/project endpoints |

### Login Page
![Login page](docs/screenshots/login.png)

### Dashboard
![Dashboard page](docs/screenshots/dashboard.png)

### Projects List & Create
![Projects page](docs/screenshots/projects.png)

### Project Detail & Task Management
![Project tasks page](docs/screenshots/projecttask.png)

### Employees Directory & Create
![Employees page](docs/screenshots/employees.png)

### Swagger API Docs
![Swagger API documentation](docs/screenshots/swagger.png)

## Tech Stack
| Layer | Technology |
| --- | --- |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic 2, bcrypt, PyJWT, python-multipart |
| Database | PostgreSQL 16 |
| File Storage | Local Docker volume (`uploads_data` mounted at `/data/uploads`) |
| Frontend | Next.js 15 (App Router), React 19, CSS Modules (no UI libraries) |
| Testing | Pytest + HTTPX (isolated `project_task_manager_test` database) |
| Containers | Docker & Docker Compose |
| Hosting | Ubuntu VM on Nutanix |

## Application Structure
```text
project-task-manager/
├── docs/
│   ├── PLAN.md                      # Concise architecture and design note
│   ├── PHASE1.md                    # Original multi-company proposal (with implementation status note)
│   └── screenshots/                 # Legacy screenshots (outdated; see table above)
├── backend/
│   ├── alembic/                     # Database migrations (Alembic)
│   │   ├── env.py
│   │   └── versions/                # 13 revisions (head: f2a3b4c5d6e7)
│   ├── app/
│   │   ├── api/
│   │   │   ├── deps.py              # get_authenticated_user, get_current_user, require_admin, require_super_admin
│   │   │   └── routes/              # auth, companies, dashboard, employees, progress, projects,
│   │   │                            # tasks, notifications, attachments, issues, search, views
│   │   ├── core/                    # config, database, dates (IST), exceptions, mailer,
│   │   │                            # permissions, security, uploads
│   │   ├── models/                  # SQLAlchemy ORM models & enums (11 tables)
│   │   ├── repositories/            # SQL queries (with generic BaseRepository)
│   │   ├── schemas/                 # Pydantic 2 request/response validation
│   │   ├── services/                # Business rules and atomic transactions
│   │   └── main.py                  # FastAPI app + exception handlers (/api prefix)
│   ├── tests/                       # 21 Pytest modules (isolated *_test DB)
│   ├── alembic.ini
│   ├── Dockerfile
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── create_admin.py              # Idempotent CLI for Super Admin or Company Admin (--company)
│   └── seed.py                      # Idempotent sample data script
├── frontend/
│   ├── app/
│   │   ├── login/page.js            # Split login page (/login)
│   │   ├── change-password/page.js  # Change password (/change-password)
│   │   ├── notifications/page.js    # Notification inbox (/notifications)
│   │   ├── companies/page.js        # Companies & branding (/companies)
│   │   ├── page.js                  # Admin dashboard / Employee My dashboard + board (/)
│   │   ├── projects/page.js         # Active/Archived projects, health & progress (/projects)
│   │   ├── projects/[id]/page.js    # Project detail, tasks, members, bench staffing, files (/projects/[id])
│   │   ├── projects/[id]/board/page.js  # Kanban board + task side panel (/projects/[id]/board)
│   │   ├── projects/[id]/issues/page.js # Issues, comments (@mentions), activity (/projects/[id]/issues)
│   │   ├── tasks/page.js            # Cross-project filtered task list (/tasks)
│   │   ├── workload/page.js         # Admin Workload & Bench board (/workload)
│   │   ├── calendar/page.js         # Due-date calendar (/calendar)
│   │   ├── progress/page.js         # Weekly/Monthly progress & pie chart (/progress)
│   │   ├── employees/page.js        # Employee directory, alerts & password reset (/employees)
│   │   ├── layout.js                # Shared root layout using AuthShell
│   │   └── globals.css              # Purple/magenta theme, light/dark variables, base styles
│   ├── components/                  # AuthShell, Navbar, CommandSearch, TaskSidePanel,
│   │                                # ProjectMembers, ProjectAttachments, StateMessage, Badge
│   ├── lib/                         # api.js, color.js, status.js
│   ├── next.config.mjs              # Rewrites /api/* -> backend:8000; 15mb proxy body limit
│   └── Dockerfile
├── docker-compose.yml               # Runs db (internal), backend (127.0.0.1:8000), frontend (3000)
├── .env.example                     # Environment variable template (placeholders only)
├── .gitignore
├── AGENTS.md                        # Repository guidelines
└── README.md
```

## Database Design (ER Diagram)
```mermaid
erDiagram
    companies ||--o{ employees : "company_id (RESTRICT)"
    companies ||--o{ projects : "company_id (RESTRICT)"
    employees ||--o{ projects : "archived_by (SET NULL)"
    projects ||--o{ project_members : "project_id (CASCADE)"
    employees ||--o{ project_members : "employee_id (CASCADE)"
    projects ||--o{ tasks : "project_id (CASCADE)"
    employees ||--o{ tasks : "assigned_to (SET NULL)"
    tasks ||--o{ task_activities : "task_id (CASCADE)"
    employees ||--o{ notifications : "recipient_id (CASCADE)"
    employees ||--o{ notifications : "actor_id (SET NULL)"
    projects ||--o{ notifications : "project_id (CASCADE)"
    tasks ||--o{ notifications : "task_id (CASCADE)"
    projects ||--o{ attachments : "project_id (CASCADE)"
    tasks ||--o{ attachments : "task_id (CASCADE)"
    employees ||--o{ attachments : "uploaded_by (SET NULL)"
    projects ||--o{ issues : "project_id (CASCADE)"
    tasks ||--o{ issues : "task_id (SET NULL)"
    employees ||--o{ issues : "reporter_id (SET NULL)"
    employees ||--o{ issues : "assigned_to (SET NULL)"
    issues ||--o{ issue_comments : "issue_id (CASCADE)"
    employees ||--o{ issue_comments : "author_id (SET NULL)"
    issues ||--o{ issue_activities : "issue_id (CASCADE)"
    employees ||--o{ issue_activities : "actor_id (SET NULL)"

    companies {
        int id PK
        varchar(150) name "NOT NULL, UNIQUE"
        varchar(7) brand_color "NULL (#RRGGBB)"
        varchar(120) logo_key "NULL"
        varchar(50) logo_content_type "NULL"
        timestamptz created_at "NOT NULL"
    }

    employees {
        int id PK
        int company_id FK "NOT NULL, INDEX, ON DELETE RESTRICT"
        varchar(120) name "NOT NULL"
        varchar(60) username "NOT NULL, UNIQUE"
        varchar(255) email "NOT NULL, UNIQUE"
        varchar(100) role "NOT NULL"
        bool is_admin "NOT NULL DEFAULT false"
        bool is_super_admin "NOT NULL DEFAULT false"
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

    project_members {
        int id PK
        int project_id FK "NOT NULL, INDEX, ON DELETE CASCADE"
        int employee_id FK "NOT NULL, INDEX, ON DELETE CASCADE"
        timestamptz added_at "NOT NULL"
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

    notifications {
        int id PK
        int recipient_id FK "NOT NULL, INDEX, ON DELETE CASCADE"
        int actor_id FK "NULL, ON DELETE SET NULL"
        notification_type type "TASK_* | ISSUE_* | COMMENT_MENTION"
        varchar(500) message "NOT NULL"
        int task_id FK "NULL, INDEX, ON DELETE CASCADE"
        int project_id FK "NULL, INDEX, ON DELETE CASCADE"
        bool is_read "NOT NULL DEFAULT false, INDEX"
        timestamptz created_at "NOT NULL, INDEX"
    }

    attachments {
        int id PK
        int project_id FK "NOT NULL, INDEX, ON DELETE CASCADE"
        int task_id FK "NULL, INDEX, ON DELETE CASCADE"
        int uploaded_by FK "NULL, INDEX, ON DELETE SET NULL"
        varchar(255) original_filename "NOT NULL"
        varchar(120) storage_key "NOT NULL, UNIQUE"
        varchar(100) content_type "NOT NULL"
        int size_bytes "NOT NULL"
        timestamptz created_at "NOT NULL"
    }

    issues {
        int id PK
        int project_id FK "NOT NULL, INDEX, ON DELETE CASCADE"
        int task_id FK "NULL, INDEX, ON DELETE SET NULL"
        int reporter_id FK "NULL, INDEX, ON DELETE SET NULL"
        int assigned_to FK "NULL, INDEX, ON DELETE SET NULL"
        varchar(200) title "NOT NULL"
        text description "NOT NULL DEFAULT ''"
        issue_severity severity "Critical | High | Medium | Low, INDEX"
        issue_status status "Open | In Progress | Resolved | Closed, INDEX"
        timestamptz resolved_at "NULL"
        timestamptz closed_at "NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
    }

    issue_comments {
        int id PK
        int issue_id FK "NOT NULL, INDEX, ON DELETE CASCADE"
        int author_id FK "NULL, INDEX, ON DELETE SET NULL"
        text body "NOT NULL"
        timestamptz created_at "NOT NULL"
    }

    issue_activities {
        int id PK
        int issue_id FK "NOT NULL, INDEX, ON DELETE CASCADE"
        int actor_id FK "NULL, ON DELETE SET NULL"
        issue_activity_action action "CREATED | ASSIGNED | STATUS_CHANGED | REOPENED | COMMENTED"
        text old_value "NULL"
        text new_value "NULL"
        timestamptz created_at "NOT NULL"
    }
```

**Notes:**
- `project_members` enforces `UNIQUE (project_id, employee_id)`.
- `tasks` has composite index `ix_tasks_project_status_position (project_id, status, position)`.
- `notifications` has composite index `ix_notifications_recipient_read_created (recipient_id, is_read, created_at)`.
- `notification_type` enum values: `TASK_ASSIGNED`, `TASK_REASSIGNED`, `TASK_STATUS_CHANGED`, `ISSUE_RAISED`, `ISSUE_ASSIGNED`, `ISSUE_STATUS_CHANGED`, `COMMENT_MENTION`.
- `is_overdue` is calculated dynamically (`due_date < today` in `Asia/Kolkata` and `status != "Completed"`), never stored.
- A new or changed `due_date` cannot be in the past (`Asia/Kolkata`). Already overdue tasks can still be edited as long as `due_date` stays unchanged.
- `task_activities` exists from the initial migration; automatic runtime logging for tasks is not implemented (issue activity logging in `issue_activities` is implemented).
- Alembic migration head: `f2a3b4c5d6e7` (13 revisions).

## Demo Usernames
After running `alembic upgrade head` and `python seed.py`, the 4 sample employees share the password you configure in `.env` under `DEMO_USER_PASSWORD` (no password is stored in code or Git):

| Name | Username | Email | Role |
| --- | --- | --- | --- |
| Aarav Sharma | `aarav` | `aarav.sharma@example.com` | Backend Developer |
| Priya Nair | `priya` | `priya.nair@example.com` | Frontend Developer |
| Rohan Verma | `rohan` | `rohan.verma@example.com` | QA Engineer |
| Meera Iyer | `meera` | `meera.iyer@example.com` | DevOps Engineer |

## Environment Variables (`.env`)
Copy `.env.example` to `.env` and replace all placeholder values. Never commit `.env`.

| Variable | Purpose |
| --- | --- |
| `POSTGRES_DB` | PostgreSQL database name |
| `POSTGRES_USER` | PostgreSQL username |
| `POSTGRES_PASSWORD` | PostgreSQL password (placeholder in `.env.example`) |
| `POSTGRES_HOST` | Database host (`db` inside Docker Compose) |
| `POSTGRES_PORT` | Database port (`5432`, internal only) |
| `DATABASE_URL` | SQLAlchemy PostgreSQL connection URL |
| `TIMEZONE` | App timezone for due-date/overdue checks (`Asia/Kolkata`) |
| `BACKEND_HOST` | Backend bind host (`0.0.0.0`) |
| `BACKEND_PORT` | Backend port (`8000`) |
| `SECRET_KEY` | Random secret used to sign JWT session cookies |
| `DEMO_USER_PASSWORD` | Password (min 8 chars) assigned to the 4 seeded employees |
| `ADMIN_PASSWORD` | Password (min 8 chars) used by `backend/create_admin.py` |
| `COOKIE_SECURE` | `false` for local HTTP / SSH tunnel; set `true` behind HTTPS |
| `SMTP_HOST` | Optional Gmail SMTP host (`smtp.gmail.com`) for overdue reminders/alerts |
| `SMTP_PORT` | Optional SMTP port (`587`, STARTTLS) |
| `SMTP_USER` | Optional sender email address (never commit real email/password) |
| `SMTP_PASSWORD` | Optional Gmail App Password (app still works without email settings) |
| `UPLOAD_DIR` | File storage directory inside backend container (`/data/uploads`, volume `uploads_data`) |
| `BACKEND_INTERNAL_URL` | Next.js rewrite target (`http://backend:8000`) |

## Roles & Permissions
No API endpoint can set `is_admin` or `is_super_admin`. Admin accounts are created via CLI (`backend/create_admin.py`).

| Role | Flags | Access Scope |
| --- | --- | --- |
| **Super Admin** | `is_admin = true`, `is_super_admin = true` | All companies. Creates/renames companies, manages branding/logos for any company, filters dashboards/progress/projects/employees/tasks/workload/calendar by `company_id`, full CRUD across active projects/tasks/members/attachments/issues, archive/restore, reset passwords, send alerts/reminders. Excluded from task assignments and workload counts. |
| **Company Admin** | `is_admin = true`, `is_super_admin = false` | Own company only (cross-company IDs return `404`; mismatched `?company_id=` returns `403`). Full CRUD for own company's projects, tasks, employees, branding/logo, archive/restore, members, attachments, issues, workload & bench (including cross-company bench staffing via `GET /api/projects/{id}/bench-candidates`), password resets, alerts/reminders. Excluded from task assignments and workload counts. |
| **Employee** | `is_admin = false`, `is_super_admin = false` | Own company only. Sees **My dashboard** + personal Kanban board (`/`), **Calendar** (own tasks only), **Tasks**, **Projects** (read-only), and **Notifications**. Can change `status` / move only their own assigned tasks. Project members can upload/download attachments (delete own), raise issues, comment with `@mentions`, and reopen issues they reported (assignees can change issue status). Receives `403` on admin-only routes and sees only `{ id, name, role }` from `GET /api/employees`. |

## API Reference
All backend endpoints live under `/api` and require authentication (`get_current_user`) except `POST /api/auth/login` and `POST /api/auth/logout`. Swagger UI is available at `http://127.0.0.1:8000/docs` (localhost only; use an SSH tunnel on the VM).

### Auth
| Method | Path | Access | Description |
| --- | --- | --- | --- |
| `POST` | `/api/auth/login` | Public | Sign in with `username` and `password`. Sets `HttpOnly` JWT cookie (`access_token`, 8-hour expiry). Returns `401` on invalid credentials. |
| `POST` | `/api/auth/logout` | Public | Clears the `access_token` cookie. |
| `GET` | `/api/auth/me` | Authenticated | Returns the logged-in user including `company_id`, `company_name`, `company_brand_color`, `company_has_logo`, `is_admin`, `is_super_admin`, `must_change_password` (never `password_hash`). |
| `POST` | `/api/auth/change-password` | Authenticated | Changes password (`current_password`, `new_password`, `confirm_password`, min 8 chars). Clears `must_change_password`, increments `token_version`, issues a fresh cookie. |

### Companies & Branding
| Method | Path | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/api/companies` | Authenticated | Super Admin: all companies. Others: own company only. |
| `POST` | `/api/companies` | Super Admin | Create a company (`201`, `409` duplicate name). |
| `PATCH` | `/api/companies/{company_id}` | Super Admin | Rename a company (`200`, `404`, `409`). |
| `PATCH` | `/api/companies/{company_id}/branding` | Admin (own) / Super Admin | Update `brand_color` (`#RRGGBB` hex validated, nullable). |
| `POST` | `/api/companies/{company_id}/logo` | Admin (own) / Super Admin | Upload PNG, JPEG, or WEBP logo (max 2 MB, verified by magic bytes; stored in `uploads_data`). |
| `GET` | `/api/companies/{company_id}/logo` | Authenticated (own) / Super Admin | Stream company logo with `X-Content-Type-Options: nosniff`. |
| `DELETE` | `/api/companies/{company_id}/logo` | Admin (own) / Super Admin | Delete company logo (`204`). |

### Notifications (Module A)
Scoped strictly to the signed-in user (`get_current_user`). Created atomically in the same transaction on task assign/reassign/status change, issue raised/assigned/status change/reopen, and comment `@username` mention (never for the actor, never across companies).

| Method | Path | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/api/notifications` | Authenticated | Paginated history (`unread_only`, `page`, `page_size`). Returns `{ items, total, unread_count, page, page_size, total_pages }`. |
| `GET` | `/api/notifications/unread-count` | Authenticated | Returns `{ unread_count }`. |
| `PATCH` | `/api/notifications/{notification_id}/read` | Authenticated | Mark one notification read (`404` if missing or owned by another user). |
| `POST` | `/api/notifications/read-all` | Authenticated | Mark all unread notifications for the signed-in user as read. |

### Dashboard & Progress
| Method | Path | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/api/dashboard` | Admin | Optional `?company_id=` (Super Admin). Returns `total_projects`, `total_tasks`, `status_counts` (`todo`, `in_progress`, `review`, `completed`), `overdue_tasks`, `tasks_per_employee` (excludes admins and archived projects). |
| `GET` | `/api/dashboard/me` | Authenticated | Logged-in user's own active tasks and counts (excludes archived projects, overdue first). |
| `GET` | `/api/progress` | Admin | Optional `?company_id=` (Super Admin). Last 8 weeks and 6 months created vs completed (`Asia/Kolkata`), `status_counts`, and per-person breakdown including `review` (excludes admins and archived projects). |

### Employees
| Method | Path | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/api/employees` | Authenticated | Optional `?company_id=` (Super Admin). Admin: full non-admin list with `overdue_count` and `due_soon_count`. Employee: `{ id, name, role }` only. Never returns `password_hash`. |
| `GET` | `/api/employees/{employee_id}` | Admin | Get one employee (`404` missing or other company). |
| `POST` | `/api/employees` | Admin | Create non-admin employee (`201`, `409` duplicate username/email, `422` validation). |
| `POST` | `/api/employees/{employee_id}/alert` | Admin | Email employee via Gmail SMTP (`STARTTLS`) with custom message (max 500 chars) and overdue/due-soon tasks (`422`, `502`, `503`). |
| `POST` | `/api/employees/{employee_id}/reset-password` | Admin | Generate one-time temporary password (`Cache-Control: no-store`), set `must_change_password = true`, increment `token_version` to revoke old sessions. |

### Projects, Archive (Module C), Members, Bench & Attachments (Module D)
| Method | Path | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/api/projects` | Authenticated | Active projects (`?archived=true` for archived; optional `?company_id=` for Super Admin). Includes dynamic `health_status` (`On track` / `At risk` / `Delayed`) and progress metrics. |
| `GET` | `/api/projects/{project_id}` | Authenticated | Project detail including `is_archived`, `archived_at`, `archived_by`, `archived_by_name`, health, and progress (`404` other company). |
| `POST` | `/api/projects` | Admin | Create project (`201`, `422`). |
| `PATCH` | `/api/projects/{project_id}` | Admin | Update project (`409` if archived). |
| `POST` | `/api/projects/{project_id}/archive` | Admin | Archive without deleting data; records `archived_at` and `archived_by` (`409` already archived). |
| `POST` | `/api/projects/{project_id}/restore` | Admin | Restore project; clears `archived_at`/`archived_by` (`409` not archived). |
| `DELETE` | `/api/projects/{project_id}` | Admin | Delete an active project (`204`, `409` if archived). |
| `GET` | `/api/projects/{project_id}/tasks` | Authenticated | List tasks for a project (supports filter/search/sort params below). |
| `GET` | `/api/projects/{project_id}/members` | Authenticated | List project members with `company_id`, `company_name`, and `is_external`. |
| `GET` | `/api/projects/{project_id}/bench-candidates` | Admin | Optional `?qualification=`. Lists non-admin employees from **other companies** who have **0 open tasks** (on bench) and aren't already members of the project. Returns **only** `employee_id`, `name`, `role`, `company_id`, `company_name` (no email/username/password/foreign tasks). |
| `POST` | `/api/projects/{project_id}/members` | Admin | Add same-company non-admin employee, OR a cross-company non-admin employee **only if currently on bench** (0 open tasks in non-archived projects; busy cross-company returns `422`). Returns `201`, `404`, `409` duplicate/archived. |
| `DELETE` | `/api/projects/{project_id}/members/{employee_id}` | Admin | Remove a member (`204`, `404`, `409` archived). |
| `GET` | `/api/projects/{project_id}/attachments` | Authenticated | List project/task attachments (`?task_id=` optional). |
| `POST` | `/api/projects/{project_id}/attachments` | Member / Admin | Upload PNG, JPEG, GIF, WEBP, or PDF (max 10 MB, verified by magic bytes; `uploads_data` volume under UUID keys). Returns `403`, `404`, `409` archived, `413` >10 MB, `422` invalid bytes. |
| `GET` | `/api/attachments/{attachment_id}/download` | Member / Admin | Checked on every request. Streams file with `X-Content-Type-Options: nosniff` (`?inline=true` for image preview). |
| `DELETE` | `/api/attachments/{attachment_id}` | Uploader / Admin | Delete metadata and stored file (`204`, `403`, `404`, `409` archived). |

**Archive rules:** Archived projects are hidden from active lists and shown under **Archived**. Creating, editing, moving, deleting, or reminding tasks—plus managing members, attachments, or issues—returns `409 Conflict`. Existing tasks in archived projects are excluded from dashboards, Progress, alerts, and global `GET /api/tasks` lists until restored.

**Cross-company bench rules:**
- An employee is considered **On Bench** when they are non-admin and have `0` open (`status != "Completed"`) tasks across all non-archived projects (completed-only and archived-only tasks count as on bench).
- Admins search other companies' benched staff by qualification/role substring (`employee.role`) via `GET /api/projects/{id}/bench-candidates?qualification=...` and add them to `project_members`.
- Once added as a project member, the external employee can be assigned tasks and issues on that project (and appears with their company label in project task/board/issue assignee dropdowns). Non-member cross-company assignments still return `422`.

### Tasks & Kanban Board (Module B)
| Method | Path | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/api/tasks` | Authenticated | List active (non-archived) tasks across projects (supports filter/search/sort params below). |
| `POST` | `/api/tasks` | Admin | Create task (`201`, `404`, `409` archived, `422` validation/past due date/admin or non-member cross-company assignee). Auto-adds assignee to `project_members`. |
| `GET` | `/api/tasks/{task_id}` | Authenticated | Get one task with dynamic `is_overdue`. |
| `PATCH` | `/api/tasks/{task_id}` | Admin / Assignee (`status` only) | Partial update. Auto-adds new assignee to `project_members`. Assigning to admin or non-member cross-company employee returns `422`. |
| `PATCH` | `/api/tasks/{task_id}/move` | Admin / Assignee (own) | Atomic Kanban move & reorder (`status`, `position`, `before_task_id`, `after_task_id`). Preserves hidden task positions when filtered. Reordering alone sends no notification and preserves `completed_at`. |
| `DELETE` | `/api/tasks/{task_id}` | Admin | Delete task (`204`, `404`, `409` archived). |
| `POST` | `/api/tasks/{task_id}/remind` | Admin | Send overdue email reminder via Gmail SMTP (`422` not overdue/unassigned, `409` archived, `502`, `503`). |

**Query parameters on `GET /api/tasks` and `GET /api/projects/{project_id}/tasks`:**
- `company_id` (`GET /api/tasks` only; Super Admin)
- `project_id` (`GET /api/tasks` only)
- `status`: `Todo` (displayed as `To Do`), `In Progress`, `Review` (not Completed), `Completed`
- `priority`: `Low`, `Medium`, `High`
- `assigned_to`: employee ID
- `unassigned`: `true` (cannot combine with `assigned_to` -> `422`)
- `overdue`: `true` (`GET /api/tasks` only; dynamically computed in `Asia/Kolkata`)
- `search`: case-insensitive keyword match across `title` and `description` (`%`, `_`, `\` escaped)
- `sort_by`: `created_at` (default), `priority`, `due_date`, `position`
- `sort_order`: `asc` or `desc`

### Issues (Module E)
| Method | Path | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/api/projects/{project_id}/issues` | Authenticated | List issues (`?status=`, `?severity=`). |
| `POST` | `/api/projects/{project_id}/issues` | Member / Admin | Raise issue (optional `task_id` link in the same project; `409` archived). |
| `GET` | `/api/issues/{issue_id}` | Authenticated | Issue detail with comments and `issue_activities` (`404` other company). |
| `PATCH` | `/api/issues/{issue_id}` | Admin / Assignee / Reporter | **Admin:** assign (`assigned_to`, same-company or project member) or edit details. **Assignee or admin:** change status (`Open`, `In Progress`, `Resolved`, `Closed`). Reopening requires reporter or admin. |
| `POST` | `/api/issues/{issue_id}/reopen` | Reporter / Admin | Reopen `Resolved`/`Closed` issue back to `Open` (`409` already active/archived). |
| `POST` | `/api/issues/{issue_id}/comments` | Member / Admin | Add comment; `@username` mentions notify matching same-company employees. |

### Search & Manager Views
| Method | Path | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/api/search` | Authenticated | Global `Ctrl+K` search (`?q=...`, max 120 chars) across projects, tasks, and issues within caller's company scope (Super Admin: all). |
| `GET` | `/api/workload` | Admin | Optional `?company_id=` (Super Admin). Open tasks per employee plus `Unassigned`. Frontend (`/workload`) adds **On Bench** summary pills, `All` / `On Bench` / `Assigned` tabs, and drag-and-drop reassignment. |
| `GET` | `/api/calendar` | Authenticated | `?month=YYYY-MM` (optional `?company_id=` for Super Admin). Active tasks by due date; employees see only their own. |

### Frontend Features
- **Theme & Branding:** Default purple/magenta gradient (`#2a0f5e` → `#d01aa8`) with white light background, split SVG-curved login page, deep violet sidebar, pill primary buttons, light/dark toggle (`localStorage`), and per-company logo + brand color overrides with automatic readable text contrast.
- **Project Health:** Computed dynamically — `Delayed` if >25% of open tasks are overdue, `At risk` if any open task is overdue, otherwise `On track`.
- **Productivity:** Clickable dashboard cards/rows/pie legend linking to `/tasks?...`, task side panel with inline edit & file attachments, `Ctrl+K` search dialog, and Undo toast after moving a task.
- **Kanban:** Per-project board (`/projects/[id]/board`) and employee personal board on `/` using native browser drag-and-drop plus mobile status dropdowns.

## Run Locally with Docker Compose
1. Create `.env` from `.env.example` and replace all placeholder values (`POSTGRES_PASSWORD`, `DATABASE_URL`, `SECRET_KEY`, `DEMO_USER_PASSWORD`, `ADMIN_PASSWORD`, optional `SMTP_*`). Keep `UPLOAD_DIR=/data/uploads` and `COOKIE_SECURE=false` for local HTTP.
2. Build and start all 3 containers:
   ```bash
   docker compose up -d --build
   ```
3. Run database migrations:
   ```bash
   docker compose exec backend alembic upgrade head
   ```
4. Seed sample data and create admin account(s) (both idempotent):
   ```bash
   docker compose exec backend python seed.py
   docker compose exec backend python create_admin.py
   # Optional: create a Company Admin for a specific company
   docker compose exec backend python create_admin.py --company "Acme Corp" --username acme_admin --name "Acme Admin" --email admin@acme.example
   ```
5. Open:
   - Web UI: `http://localhost:3000` (redirects to `/login`)
   - Swagger API docs (localhost only): `http://127.0.0.1:8000/docs`
   - PostgreSQL port `5432` is intentionally not exposed.

> **10 MB Upload Proxy:** `frontend/next.config.mjs` sets `experimental.middlewareClientMaxBodySize: "15mb"` so 10 MB uploads plus multipart headers reach FastAPI cleanly (backend enforces exact 10 MB -> `413`).

## Run Tests
Tests run against an isolated `project_task_manager_test` database and never modify your main database:
```bash
docker compose exec backend pytest -v
```
Current suite: **21 test modules, 83 tests**.

## Deploy / Update on the Nutanix Ubuntu VM
Inside the cloned `project-task-manager` directory on the VM:
1. Ensure `.env` exists (`cp .env.example .env`) with strong values for `POSTGRES_PASSWORD`, `SECRET_KEY`, `DEMO_USER_PASSWORD`, `ADMIN_PASSWORD`, `UPLOAD_DIR=/data/uploads`, and optional `SMTP_*`. Lock permissions: `chmod 600 .env`. Never commit `.env`, `backups/`, or `docs/assignment.pdf`.
2. Back up PostgreSQL before pulling/migrating (create `backups/` if missing):
   ```bash
   mkdir -p backups
   docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > backups/pre_update_$(date +%Y%m%d_%H%M%S).sql
   ```
3. Pull the latest code, rebuild both backend and frontend, apply migrations, and verify services:
   ```bash
   git pull origin main
   docker compose up -d --build
   docker compose exec backend alembic upgrade head
   docker compose ps
   ```
4. Only on a **fresh** VM database (or when adding a new admin):
   ```bash
   docker compose exec backend python seed.py
   docker compose exec backend python create_admin.py
   ```
5. Access Swagger securely from your laptop without exposing port `8000`:
   ```bash
   ssh -L 8000:127.0.0.1:8000 <vm-user>@<vm-ip>
   ```
   Open `http://127.0.0.1:8000/docs`. The web UI runs on port `3000` (or forward with `-L 3000:127.0.0.1:3000`).
6. Keep the `uploads_data` and `postgres_data` Docker volumes intact when rebuilding/updating containers (do not run `docker compose down -v`).

## Known Limitations & Scope Notes
- **`task_activities` is unused at runtime:** The table exists from the initial migration, but automatic task activity logging and task activity endpoints are not implemented. Issue activity history (`issue_activities`) is implemented.
- **No self-sign-up or email password reset:** Admins create accounts and issue temporary reset passwords from `/employees`.
- **No company deletion endpoint:** `companies` uses `ON DELETE RESTRICT` to prevent deleting companies that still own employees or projects.
- **Cross-company bench matching & access:** Bench matching compares `qualification` as a case-insensitive substring against `employee.role` (no separate skills table or manual bench status flag). External project members can be assigned tasks and issues on the foreign project, but direct project page/API access (`can_access_project`) is currently still scoped to the owning company and Super Admin.
- **Unpaginated task & search lists:** `GET /api/tasks`, `GET /api/projects/{id}/tasks`, and `GET /api/search` return unpaginated lists (only `GET /api/notifications` is server-side paginated).
- **Local volume file storage:** Uploaded attachments and company logos are stored in the `uploads_data` Docker volume rather than external object storage.
- **No automated scheduled backups:** Database backups must be run manually (or via VM cron) before migrations/updates.
- **Screenshots:** The 6 screenshots in `docs/screenshots/` are outdated (from `a5eec00`).

## Assessment Requirements Checklist
- [x] Create, list, update, archive/restore, and delete active projects
- [x] Create, view, edit, move/reorder, and delete tasks assigned to employees
- [x] Task statuses: `Todo` (shown as `To Do`), `In Progress`, `Review`, `Completed`
- [x] Filter tasks by status, priority, assignee (`unassigned=true`), company, project, overdue; search and sort
- [x] Dashboards, Progress charts, Project health, Calendar, and Workload & Bench board
- [x] Cookie-based login with Super Admin, Company Admin, and Employee roles; password change & admin reset
- [x] Modules A–E: Notifications, Kanban board, Project Archive, Members & Attachments, Issues with `@mentions` & activity
- [x] Cross-company bench candidate discovery (minimal fields) and project member staffing
- [x] Multi-company isolation, branding (logo + color), light/dark mode, `Ctrl+K` search, side panel, move undo
- [x] Pytest test suite (21 files, 83 tests) against isolated `project_task_manager_test` DB
- [x] Clean layered OOP architecture, Alembic migrations (13 revisions), ER diagram, API docs, `.env.example`, and README

## Author
- **Wasim** ([@wasimakrm01444-afk](https://github.com/wasimakrm01444-afk))
