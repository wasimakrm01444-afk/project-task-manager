@[c:\Users\HP\Documents\project-task-manager] I am a beginner. The attached PDF is a job assessment. Build it with me, one phase at a time, meeting every requirement in the PDF.

RULES
- Before each phase, show your steps and wait for my OK.
- Write simple, readable code and explain it in simple English.
- Run the app and tests after coding and show the real output. Never claim something works unless you ran it.
- Never put passwords in code or Git. Do not commit or push until I say so.
- Ask before changing any decision below or adding a library.

STACK
Python, FastAPI, SQLAlchemy 2, Alembic (database migrations), Pydantic 2, PostgreSQL, Next.js (App Router) with CSS Modules, Pytest, Docker Compose. Hosting: our Ubuntu VM on Nutanix.

STRUCTURE
backend/app: core, models, schemas, repositories (with BaseRepository), services, api/routes. Also backend/tests and seed.py. frontend: app, components, lib/api.js. Routes handle HTTP, services hold rules, repositories hold queries.

DATABASE
- employees: id, name, email (unique), role, created_at
- projects: id, name, description, created_at, updated_at
- tasks: id, project_id (cascade delete), assigned_to (set null), title, description, status (Todo, In Progress, Completed), priority (Low, Medium, High), due_date (optional), created_at, updated_at
- task_activities: id, task_id (cascade delete), action (CREATED, REASSIGNED, STATUS_CHANGED), old_value, new_value, created_at

FEATURES AND RULES
- Everything in the PDF. Add employee list and create with a simple page.
- Filter by status and employee (including `unassigned=true`), search title and description, sort by created date, priority or due date. Both `GET /api/projects/{project_id}/tasks` and `GET /api/tasks` support these filters together.
- A new or changed due date cannot be in the past. Overdue means due before today and not Completed, using Asia/Kolkata time. Calculate it, do not store it.
- [SKIPPED] Log task activity in the same transaction as the change, only when a value really changes. (Existing `task_activities` table is kept in PostgreSQL.)
- Trim text, reject blanks, and return clear 404, 422 and 409 errors. Task description is optional (if omitted, save empty string `""`; no DB change; if sent as `null`, return 422). Task title stays required.
- Dashboard shows totals, status counts, overdue count and tasks per employee, including Unassigned.
- Every screen has loading, empty and error states. No login.
- The frontend calls /api, which Next.js rewrites to the backend (keep the /api prefix, e.g. /api/:path* -> http://backend:8000/api/:path*).

PHASES
0 Setup. 1 Database and models. 2 Seed data (safe to run twice). 3 Project and employee APIs. Then run the database and backend on the VM once, guiding me step by step. 4 Task API. 5 Search, filter, sort. 6 Activity log (SKIPPED — keep existing `task_activities` table). 7 Dashboard and overdue. 8 Extra test phase (SKIPPED — API tests already added in phases 3, 4, 5, and 7). 9 Frontend, page by page. 10 Docker for all three containers. 11 Deploy to the VM. 12 README, ER diagram, API details, screenshot list, and a check of every PDF requirement.
Extras (SKIPPED): health check and logging, Kanban board, nightly database backup.

AFTER EACH PHASE
Explain the changes file by file, ask me 3 review questions one at a time, and give me one small change to make myself. Then wait for me to say commit.

START NOW WITH PHASE 0 ONLY
Create the folder "project-task-manager" in my Documents. Save this whole prompt as docs/PLAN.md and the rules as AGENTS.md in the main folder. Copy the PDF to docs/assignment.pdf, or ask me if you cannot. Create .gitignore (exclude .env files, node_modules, .next, __pycache__, .venv, logs, backups and docs/assignment.pdf), .env.example and a starter README. Run git init, use branch main, and add origin https://github.com/wasimakrm01444-afk/project-task-manager.git. If that repository is not found, tell me. Then show git remote -v and git status, and stop.
