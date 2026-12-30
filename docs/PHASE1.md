# Phase 1 Plan — Multi-Company Scope, My Tasks, Filters, Pagination, Inline & Bulk Edit

> **Status (Updated):** Historical Phase 1 design proposal. Check [README.md](../README.md) and [PLAN.md](PLAN.md) for the live implemented API and schema.
> - **Implemented:** `companies`, `is_super_admin`, company scoping/isolation, `create_admin.py --company`, `project_members` (including cross-company bench staffing), `GET /api/tasks?company_id=&overdue=true`, `GET /api/dashboard?company_id=`, `GET /api/progress?company_id=`.
> - **Not implemented / changed:** `GET /api/tasks/my`, `PATCH /api/tasks/bulk`, `role` filter on `/tasks`, `/my-tasks` page, and paginated `{ items, total, page, total_pages }` shape on task list endpoints (task lists return flat arrays; `/` serves My Dashboard + personal Kanban board).
> - **Original base branch:** `password-and-phase1` (after migration `d4e5f6a7b8c9`).

---

## 1. Goals
1. Introduce **companies** (`companies` table) and scope `employees` and `projects` to a company, backfilling all existing rows into one default company.
2. Add **Super Admin** visibility across all companies while restricting everyone else in the backend to their own company.
3. Add a **`My Tasks`** view grouped into **Overdue**, **Today**, **Upcoming**, and **No due date** (`Asia/Kolkata`).
4. Upgrade the **Task List** with filters by `company`, `project`, `assignee`, `role`, `status`, and `priority`, plus **server-side pagination**.
5. Support **inline editing** on task rows and an **admin-only atomic bulk update** (all succeed or all roll back).
6. Keep the schema clean so a future **`project_members`** table can lend employees across companies without refactoring tasks or projects.

---

## 2. Database Design & Exact Migrations

### Why tasks inherit `company_id` from `projects` (no `tasks.company_id` column)
- Every task already belongs to one project (`tasks.project_id -> projects.id`, `NOT NULL`, `ON DELETE CASCADE`).
- Storing `company_id` on `tasks` too would duplicate data and allow impossible states (e.g. a task saying Company A inside a Company B project).
- Querying through `Task.project_id -> Project.company_id` guarantees one source of truth and makes cross-company access easy to reason about later with `project_members`.

### Why we plan for `project_members` now (table NOT created in Phase 1)
Later, lending an employee from Company B to a Company A project should not break existing queries. Design rules to follow in Phase 1:
- Keep **`employees.company_id`** as the employee's *home* company.
- Keep **`projects.company_id`** as the project's *owning* company.
- Centralize access checks in **one helper module** (e.g. `backend/app/core/permissions.py` or methods on `AccessService` / repositories) such as:
  - `visible_project_ids(user)`
  - `can_access_project(user, project)`
  - `can_assign_employee_to_project(employee, project)`
- In Phase 1, those helpers check `project.company_id == user.company_id` (unless `user.is_super_admin`).
- In Phase 2, adding `project_members(project_id, employee_id, role_in_project, added_at)` only requires extending those central helpers (plus `UNION` with memberships) — **no schema changes to `tasks`, `projects`, or `employees`**.

### Exact Alembic migrations (chained after `d4e5f6a7b8c9`)

#### Migration 1: `e5f6a7b8c9d0_add_companies_and_company_scope.py`
1. Create **`companies`** table:
   - `id` `INTEGER PRIMARY KEY`
   - `name` `VARCHAR(150) NOT NULL UNIQUE`
   - `created_at` `TIMESTAMPTZ NOT NULL DEFAULT now()`
2. Insert the default company (idempotent check if missing):
   - e.g. `name = 'Default Company'`
3. Add **nullable** `company_id` columns first so existing rows survive safely:
   - `employees.company_id` `INTEGER NULL REFERENCES companies(id) ON DELETE RESTRICT`
   - `projects.company_id` `INTEGER NULL REFERENCES companies(id) ON DELETE RESTRICT`
4. Backfill existing data:
   - `UPDATE employees SET company_id = <default_company_id> WHERE company_id IS NULL`
   - `UPDATE projects SET company_id = <default_company_id> WHERE company_id IS NULL`
5. Alter both columns to **`NOT NULL`** and add indexes:
   - `employees.company_id` -> `NOT NULL`, index `ix_employees_company_id`
   - `projects.company_id` -> `NOT NULL`, index `ix_projects_company_id`
6. Add composite/filter indexes on `tasks` for fast Phase 1 filtering and pagination:
   - `ix_tasks_priority` on `tasks(priority)`
   - `ix_tasks_due_date` on `tasks(due_date)`
   - (existing indexes on `project_id`, `assigned_to`, `status` stay)
7. `downgrade()`:
   - Drop new indexes (`ix_tasks_due_date`, `ix_tasks_priority`, `ix_projects_company_id`, `ix_employees_company_id`)
   - Drop `projects.company_id` and `employees.company_id`
   - Drop `companies` table.

> **Decision to confirm before coding:** Should `employees.company_id` be `NOT NULL` for Super Admin too (home = Default Company), or nullable for Super Admin? Keeping it **`NOT NULL`** (placed in Default Company) is simpler and avoids null checks everywhere.

#### Migration 2: `f6a7b8c9d0e1_add_is_super_admin_to_employees.py`
*(Can be combined with Migration 1 if preferred; kept separate here so each step is easy to review and roll back.)*
1. Add `employees.is_super_admin` `BOOLEAN NOT NULL DEFAULT false`.
2. Backfill existing `admin` user (`username = 'admin'`):
   - Keep `is_admin = true` AND set `is_super_admin = true` so the existing bootstrap admin retains cross-company access (or explicitly choose whether `create_admin.py` creates Super Admin — see Breaking Changes / Questions below).
3. `downgrade()`:
   - Drop `employees.is_super_admin`.

*(Note: Keep **`is_admin`** for company admins and add **`is_super_admin`** for platform-wide cross-company admins, instead of replacing `is_admin`. That keeps existing checks simple: every Super Admin also has `is_admin = true`.)*

---

## 3. Roles & Company Access Rules (Enforced in Backend)

| Role | Flags | Companies visible | Projects & Tasks | Employees | Bulk Update |
| --- | --- | --- | --- | --- | --- |
| **Super Admin** | `is_admin=true`, `is_super_admin=true` | All companies; can create/rename companies and switch/filter by `company_id` | Full CRUD across all companies | Full view/create/reset/alert across all companies (filterable by `company_id`) | Allowed across companies (task company must still match assignee company in Phase 1) |
| **Company Admin** | `is_admin=true`, `is_super_admin=false` | Own company only | Full CRUD in own company; `404` (or `403` — pick one consistently; **`404`** avoids leaking IDs from other companies) on Company B records | Full view/create/reset/alert in own company only; cannot assign tasks to Company B employees or admins | Allowed for tasks inside own company only; fails atomically if any task ID is outside own company |
| **Employee** | `is_admin=false`, `is_super_admin=false` | Own company only | Read-only in own company; can update **`status` only** on tasks assigned to them | Restricted `{ id, name, role }` list in own company only | **`403 Forbidden`** |

### Security rules
- Never trust `company_id` from a request body or query param for non-Super-Admin users:
  - Non-Super-Admin `company_id` query filter different from `current_user.company_id` → return **`403 Forbidden`** (or empty list? Recommend **`403`** on explicit cross-company access attempt, and `404` on `/projects/{other_id}` / `/tasks/{other_id}` / `/employees/{other_id}` so record existence is never leaked).
  - Non-Super-Admin creating a project or employee always forces `company_id = current_user.company_id` (or rejects mismatched `company_id` with `403`).
- Assigning a task in Company A to an employee in Company B returns **`422 BusinessValidationError`** in Phase 1 (until `project_members` exists).
- No API endpoint can set `is_admin` or `is_super_admin`.
- Update `backend/create_admin.py` to support creating/ensuring the bootstrap Super Admin in Default Company (idempotent).

---

## 4. Exact API Changes

All routes stay under `/api`, keep `get_current_user` (blocking `must_change_password`), and keep routes / services / repositories separated.

### A. Companies (NEW — `routes/companies.py`, `services/company_service.py`, `repositories/company_repository.py`, `schemas/company.py`, `models/company.py`)
- `GET /api/companies`
  - **Super Admin:** returns all companies (`[{ id, name, created_at }]`).
  - **Company Admin / Employee:** returns only `[own company]`.
- `POST /api/companies` (**Super Admin only**, `403` otherwise)
  - Body: `{ name }` (trimmed, non-blank, unique → `409` on duplicate). Returns `201`.
- `PATCH /api/companies/{company_id}` (**Super Admin only**)
  - Body: `{ name }`. Returns `200`, `404`, `409`.
- *(No `DELETE /api/companies/{id}` in Phase 1 because `ON DELETE RESTRICT` prevents deleting companies with data.)*

### B. Auth & Employees
- `EmployeeResponse` adds:
  - `company_id: int`
  - `company_name: str`
  - `is_super_admin: bool = False`
- `EmployeeCreate` adds optional `company_id: int | None = None`:
  - **Super Admin:** may pass `company_id` (required if choosing another company; defaults to Default Company or `422` if missing).
  - **Company Admin:** forced to own `company_id` (mismatch → `403`).
- `GET /api/employees` accepts optional `company_id` (Super Admin only) and optional `role` filter. Always scoped to own company for non-Super-Admin.
- `GET /api/employees/{id}`, `POST /api/employees/{id}/alert`, `POST /api/employees/{id}/reset-password`: scoped to own company for Company Admin (Company B ID → `404`).

### C. Projects
- `ProjectResponse` adds `company_id: int` and `company_name: str`.
- `ProjectCreate` adds optional `company_id: int | None = None` (Super Admin selects company; Company Admin forced to own company).
- `GET /api/projects` accepts optional `company_id` (Super Admin only; Company Admin/Employee always scoped to own company).
- `GET /api/projects/{id}`, `PATCH /api/projects/{id}`, `DELETE /api/projects/{id}`, `GET /api/projects/{id}/tasks`: scoped to own company (Company B ID → `404`).

### D. My Tasks (NEW endpoint)
- `GET /api/tasks/my` (any logged-in user; uses session `current_user.id` only — ignores any client-supplied user ID)
  - Returns tasks assigned to `current_user` grouped using `Asia/Kolkata` date (`today`):
    ```json
    {
      "today": "2026-12-29",
      "counts": {
        "overdue": 1,
        "today": 2,
        "upcoming": 3,
        "no_due_date": 1
      },
      "overdue": [ /* due_date < today and status != Completed */ ],
      "today_tasks": [ /* due_date == today and status != Completed */ ],
      "upcoming": [ /* due_date > today and status != Completed */ ],
      "no_due_date": [ /* due_date IS NULL and status != Completed */ ]
    }
    ```
  - Optional query param `include_completed=false` (default `false` so the action lists stay focused; when `true`, adds a `completed` array or includes them if requested).
  - Note: register `GET /api/tasks/my` **above** `GET /api/tasks/{task_id}` in `routes/tasks.py` so FastAPI does not try to parse `"my"` as an integer `task_id`!
  - *(Also decide whether to keep `GET /api/dashboard/me` as-is for the summary cards on `/` — yes, keep it so existing tests and My Dashboard keep working.)*

### E. Task List with New Filters & Server-Side Pagination
- `GET /api/tasks` (and `GET /api/projects/{project_id}/tasks`)
  - New query parameters (all combinable):
    - `company_id: int | None` (Super Admin filters any company; non-Super-Admin gets `403` if mismatched)
    - `project_id: int | None`
    - `assigned_to: int | None` / `unassigned: bool = false` (still mutually exclusive → `422`)
    - `role: str | None` (matches assigned employee's `role`, case-insensitive exact or trimmed substring via `JOIN employees`)
    - `status: TaskStatus | None`
    - `priority: TaskPriority | None`
    - `search: str | None` (existing escaped `ILIKE` on `title` + `description`)
    - `sort_by`: `created_at` | `priority` | `due_date`
    - `sort_order`: `asc` | `desc`
    - `page: int = 1` (`ge=1`)
    - `page_size: int = 20` (`ge=1, le=100`)
  - New paginated response shape:
    ```json
    {
      "items": [ /* TaskResponse + project_name, company_id, company_name, assignee_name, assignee_role */ ],
      "total": 42,
      "page": 1,
      "page_size": 20,
      "total_pages": 3
    }
    ```
  - **Repository change:** `TaskRepository.list_filtered(...)` joins `Project` (always) and outer-joins `Employee` (for `role` filter + display metadata), applies scope & filters, runs `COUNT(*)` for `total`, then `OFFSET (page - 1) * page_size LIMIT page_size`.

### F. Bulk Task Update (NEW — admin-only, atomic)
- `PATCH /api/tasks/bulk` (**Admin or Super Admin only**, `403` for employees)
  - Register **above** `PATCH /api/tasks/{task_id}` in `routes/tasks.py`!
  - Request body:
    ```json
    {
      "task_ids": [1, 2, 3],
      "updates": {
        "status": "In Progress",
        "priority": "High",
        "assigned_to": 5,
        "due_date": "2027-01-15"
      }
    }
    ```
  - Validation & atomicity rules:
    - `task_ids`: required, non-empty, deduplicated, max e.g. `100` IDs per request (`422` if empty or over limit).
    - `updates`: at least one field among `status`, `priority`, `assigned_to` (nullable to unassign), `due_date` (nullable to clear). No `title`/`description` in bulk edit.
    - **Single database transaction:**
      1. Validate all `task_ids` exist and are inside the caller's allowed company scope (if any task is missing or belongs to another company → roll back and return `404` / `422` listing the failing task ID).
      2. If `assigned_to` is set (not `null`), validate employee exists, is not an admin, and belongs to each task's project company (`422` otherwise).
      3. If `due_date` is set and differs from a task's current `due_date`, validate it is not in the past (`Asia/Kolkata`).
      4. Update `completed_at` whenever `status` transitions to/from `Completed` (reusing the same rule as `TaskService.update_task`).
      5. Commit once at the end. If **any** validation or DB error occurs, **zero tasks are updated**.
  - Response: `{ "updated_count": 3, "items": [ /* updated TaskResponse rows */ ] }`.

### G. Dashboard & Progress scoping
- `GET /api/dashboard` and `GET /api/progress`:
  - Accept optional `company_id` query param for **Super Admin** (`None` = all companies; specific ID = that company).
  - For **Company Admin**, always scoped strictly to `current_user.company_id` (mismatch → `403`).
  - For **Employee**, still `403` (they use `/api/dashboard/me` and `/api/tasks/my`).

---

## 5. Exact Frontend Changes

1. **Navigation (`frontend/components/Navbar.js`):**
   - Add **`My Tasks`** (`/my-tasks`) for non-admin employees (and optionally admins? Wait: admins cannot be assigned tasks, so show `My Tasks` for employees only).
   - Add **`Tasks`** (`/tasks`) global filterable/paginated task list for everyone (Super Admin sees Company filter; Company Admin/Employee see own company only).
   - Add **`Companies`** (`/companies`) link for **Super Admin** only.
2. **New page: `frontend/app/my-tasks/page.js` (+ `.module.css`):**
   - Four clean sections/cards: **Overdue** (red left border), **Today** (amber left border), **Upcoming** (blue left border), **No due date** (grey left border).
   - Inline status dropdown on each task (`PATCH /api/tasks/{id}`) that updates counts and moves the task cleanly if completed.
   - Loading, empty, and error states for every section.
3. **New page: `frontend/app/tasks/page.js` (+ `.module.css`):**
   - Filter bar: **Company** (Super Admin only), **Project**, **Assignee** (+ Unassigned), **Role**, **Status**, **Priority**, **Search**, **Sort**, and **Clear filters**.
   - **Server-side pagination** controls (Previous / Page X of Y / Next + total count).
   - **Inline editing:**
     - Employees: inline **Status** select on *their own* tasks only.
     - Admins / Super Admins: inline **Status**, **Priority**, **Assignee**, and **Due Date** editing per row with immediate save + rollback + clear inline error message if the backend rejects (e.g. past due date).
   - **Bulk update bar (admin-only):**
     - Row checkboxes + "Select page" checkbox.
     - When 1+ tasks are selected, show a compact action bar with Status / Priority / Assignee / Due Date selectors and **Apply to N tasks** (`PATCH /api/tasks/bulk`).
     - Shows clear all-or-nothing error message if any selected task fails validation.
4. **New page: `frontend/app/companies/page.js` (+ `.module.css`):**
   - **Super Admin only** (`403` state otherwise).
   - List companies, create a company, rename a company inline.
5. **Update existing pages:**
   - `frontend/app/projects/page.js`: show Company column (for Super Admin) and Company dropdown when creating a project (Super Admin only).
   - `frontend/app/projects/[id]/page.js`: handle the new paginated response from `GET /api/projects/{id}/tasks`, add **Priority** filter and inline editing / bulk update reuse.
   - `frontend/app/employees/page.js`: Super Admin sees Company column, Company filter, and Company selector on Add Employee.
   - `frontend/app/page.js` & `frontend/app/progress/page.js`: Super Admin gets a Company filter dropdown; Company Admin stays scoped to their own company automatically.
   - `frontend/components/AuthShell.js`: include `company_id` and `is_super_admin` in the `setUser` equality check so cross-tab session refreshes catch company/role changes too.

---

## 6. Test Plan (Must Prove Tenant Isolation)

1. **Company isolation tests (`backend/tests/test_company_isolation.py`):**
   - Seed Company A (admin A, employee A1, project A, task A) and Company B (admin B, employee B1, project B, task B).
   - Verify **Company A Admin** and **Company A Employee**:
     - `GET /api/projects`, `/api/tasks`, `/api/employees`, `/api/companies` never return Company B rows.
     - `GET/PATCH/DELETE /api/projects/{B.id}` returns `404`.
     - `GET/PATCH/DELETE /api/tasks/{B.id}` returns `404`.
     - `GET /api/employees/{B1.id}`, `POST /api/employees/{B1.id}/alert`, `POST /api/employees/{B1.id}/reset-password` return `404`.
     - Passing `?company_id={B.id}` returns `403`.
     - Creating a task in Project A assigned to Employee B1 returns `422`.
     - `GET /api/dashboard` and `/api/progress` for Admin A count only Company A records.
   - Verify **Super Admin** can see both Company A and Company B, filter by either, and create/rename companies.
2. **My Tasks tests (`test_my_tasks.py`):**
   - Verifies IST date boundary grouping into Overdue, Today, Upcoming, No due date, excludes Completed by default, excludes other users' tasks, and respects `include_completed=true`.
3. **Task filters & pagination tests:**
   - Filters by `company_id`, `project_id`, `assigned_to`, `role`, `status`, `priority`, `search`, combined together.
   - Checks `total`, `page`, `page_size`, `total_pages`, empty out-of-range page, and `422` for `page=0` / `page_size=500`.
4. **Bulk update tests (`test_bulk_tasks.py`):**
   - Employee gets `403`.
   - Happy path updates all selected tasks and sets/clears `completed_at`.
   - **Atomicity test:** batch of 3 tasks where #1 and #2 are valid and #3 fails (missing ID, Company B ID, past due date, or admin assignee) returns error AND leaves tasks #1 and #2 **completely unchanged** in the database!
5. **Migration backfill test:**
   - Verifies existing employees and projects before migration are placed in `"Default Company"` with non-null `company_id` and no data loss.

---

## 7. What Will Break (Breaking Changes to Watch)

1. **`GET /api/tasks` and `GET /api/projects/{id}/tasks` response format changes:**
   - Currently returns a **JSON array** (`[...]`).
   - Phase 1 returns a **paginated object** (`{ items: [...], total, page, page_size, total_pages }`).
   - **Breaks:** `frontend/app/projects/[id]/page.js` and existing Pytest files (`test_tasks.py`, `test_task_filters.py`, `test_roles.py`) that expect `resp.json()` to be a list. All must be updated to read `resp.json()["items"]`.
2. **Route ordering in `backend/app/api/routes/tasks.py`:**
   - `GET /api/tasks/my` and `PATCH /api/tasks/bulk` **must** be defined before `GET /api/tasks/{task_id}` and `PATCH /api/tasks/{task_id}` or FastAPI returns `422` (`"my"` / `"bulk"` is not an integer).
3. **`employees.company_id` and `projects.company_id` become `NOT NULL`:**
   - **Breaks:** `backend/seed.py`, `backend/create_admin.py`, and Pytest fixtures (`conftest.py`, `test_roles.py`, `test_dashboard.py`, etc.) that construct `Employee(...)` or `Project(...)` directly without `company_id`.
   - Fix: seed/create Default Company in `seed.py`, `create_admin.py`, and a shared `default_company` fixture in `conftest.py`.
4. **`TRUNCATE` statement in `backend/tests/conftest.py`:**
   - Must add `companies` to `TRUNCATE TABLE task_activities, tasks, projects, employees, companies RESTART IDENTITY CASCADE`.
5. **Admin model assumption (`is_admin` vs `is_super_admin`):**
   - Existing `admin` user becomes `is_super_admin = true` (so the current owner does not get locked out of creating companies or seeing all data).
   - If you also want regular company admins, you'll need a way to create them (either a CLI script like `create_admin.py --company ...` or explicitly allowing Super Admin to create Company Admins). Confirm which option you prefer before coding.
6. **Employee creation/directory UX:**
   - `EmployeeCreate` for Super Admin requires choosing a company (defaults cleanly to Default Company if omitted so old tests/forms don't silently fail).

---

## 8. Open Decisions Before Implementing Phase 1
1. Should `GET /api/tasks` return the paginated object `{ items, total, page, page_size, total_pages }` (breaking change above), or keep `?page` optional? *(Recommended: always paginated object — simpler and consistent.)*
2. Should `employees.company_id` be `NOT NULL` for Super Admin too (assigned to Default Company)? *(Recommended: yes.)*
3. How should new **Company Admins** be created: CLI script only (matching the current *"no API can set `is_admin`"* rule), or allowed from the Super Admin UI?
4. When a Company Admin requests a **Company B** resource by ID (e.g. `GET /api/projects/{b_id}`), return **`404`** (recommended, hides IDs) or `403`?
5. Confirm whether **`My Tasks`** should hide `Completed` tasks by default (with a "Show completed" toggle).
