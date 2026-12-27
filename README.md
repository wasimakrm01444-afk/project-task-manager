# Project & Task Manager

A small internal Project & Task Management web application built step by step as a Junior Engineering Assessment.

> **Status:** Phase 0 (Setup) complete. Application code will be added phase by phase. See [`docs/PLAN.md`](docs/PLAN.md) for the full roadmap.

## Tech Stack
- **Backend:** Python, FastAPI, SQLAlchemy 2, Pydantic 2
- **Database:** PostgreSQL
- **Frontend:** Next.js (App Router) with CSS Modules
- **Testing:** Pytest
- **Containers:** Docker Compose
- **Hosting:** Ubuntu VM on Nutanix

## Planned Project Structure
```text
project-task-manager/
├── docs/
│   ├── PLAN.md            # Full build plan and requirements
│   └── assignment.pdf     # Assessment PDF (local only, ignored by Git)
├── backend/
│   ├── app/
│   │   ├── core/          # Settings and shared helpers
│   │   ├── models/        # SQLAlchemy database models
│   │   ├── schemas/       # Pydantic request/response schemas
│   │   ├── repositories/  # Database queries (with BaseRepository)
│   │   ├── services/      # Business rules
│   │   └── api/routes/    # FastAPI HTTP routes
│   ├── tests/             # Pytest test suite
│   └── seed.py            # Safe, repeatable seed script
├── frontend/
│   ├── app/               # Next.js App Router pages
│   ├── components/        # Reusable UI components + CSS Modules
│   └── lib/api.js         # API helper calling /api
├── .env.example           # Example environment variables (no real passwords)
├── .gitignore
├── AGENTS.md              # Rules for building this project
└── README.md
```

## Setup (Coming in Later Phases)
Installation, environment setup, Docker, VM deployment, ER diagram, and API documentation will be added as each phase is completed and finalized in Phase 12.

## Author
- **Wasim** ([@wasimakrm01444-afk](https://github.com/wasimakrm01444-afk))
