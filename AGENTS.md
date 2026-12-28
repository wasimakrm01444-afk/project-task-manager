# Repository Guidelines

- Keep changes minimal, readable, and aligned with the existing layered structure (`core`, `models`, `schemas`, `repositories`, `services`, `api/routes` in `backend/app/`; App Router + CSS Modules in `frontend/`).
- Never commit secrets, `.env`, or `docs/assignment.pdf`. Keep only placeholders in `.env.example`.
- Use Alembic for database schema changes; do not use `Base.metadata.create_all()` or drop existing data without explicit approval.
- Keep PostgreSQL unexposed (`5432/tcp` internal only) and backend bound to `127.0.0.1:8000` in Docker Compose.
- All backend endpoints live under `/api` and require authentication (`get_current_user`) except `POST /api/auth/login` and `POST /api/auth/logout`.
- Hash passwords with `bcrypt` and never store, log, or return plain passwords or `password_hash`.
- Calculate overdue status dynamically in `Asia/Kolkata` time (`due_date < today` and `status != "Completed"`).
- Run `docker compose exec backend pytest -v` (isolated `project_task_manager_test` DB) after backend changes and `docker compose up -d --build frontend` after frontend changes.
- Do not commit or push until explicitly asked.
- See `docs/PLAN.md` for architecture notes and `README.md` for setup, API reference, and deployment instructions.
