from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import (
    Company,
    Employee,
    Project,
    Task,
    TaskActivity,
    TaskActivityAction,
    TaskPriority,
    TaskStatus,
)
from app.repositories.company_repository import DEFAULT_COMPANY_NAME


def get_or_create_default_company(db: Session) -> Company:
    company = db.scalar(select(Company).where(Company.name == DEFAULT_COMPANY_NAME))
    if company is None:
        company = Company(name=DEFAULT_COMPANY_NAME)
        db.add(company)
        db.flush()
    return company


def get_today_ist() -> date:
    """Return today's date in the configured timezone (Asia/Kolkata)."""
    tz = ZoneInfo(get_settings().timezone)
    return datetime.now(tz).date()


def seed_employees(
    db: Session,
    demo_password_hash: str,
    company_id: int,
) -> tuple[dict[str, Employee], int]:
    """Insert sample employees (or backfill missing login fields) safely."""
    sample_employees = [
        {
            "name": "Aarav Sharma",
            "username": "aarav",
            "email": "aarav.sharma@example.com",
            "role": "Backend Developer",
        },
        {
            "name": "Priya Nair",
            "username": "priya",
            "email": "priya.nair@example.com",
            "role": "Frontend Developer",
        },
        {
            "name": "Rohan Verma",
            "username": "rohan",
            "email": "rohan.verma@example.com",
            "role": "QA Engineer",
        },
        {
            "name": "Meera Iyer",
            "username": "meera",
            "email": "meera.iyer@example.com",
            "role": "DevOps Engineer",
        },
    ]

    employees_by_email: dict[str, Employee] = {}
    created_count = 0

    for data in sample_employees:
        existing = db.scalar(select(Employee).where(Employee.email == data["email"]))
        if existing is not None:
            # Backfill username/password only if missing; never overwrite existing logins.
            if not existing.username:
                existing.username = data["username"]
            if not existing.password_hash:
                existing.password_hash = demo_password_hash
            employees_by_email[data["email"]] = existing
            continue

        employee = Employee(
            company_id=company_id,
            name=data["name"],
            username=data["username"],
            email=data["email"],
            role=data["role"],
            password_hash=demo_password_hash,
        )
        db.add(employee)
        db.flush()  # Assigns employee.id inside the current transaction
        employees_by_email[data["email"]] = employee
        created_count += 1

    return employees_by_email, created_count


def seed_projects(db: Session, company_id: int) -> tuple[dict[str, Project], int]:
    """Insert sample projects if their name does not already exist."""
    sample_projects = [
        {
            "name": "Internal Portal Redesign",
            "description": "Refresh the employee portal layout, navigation, and mobile support.",
        },
        {
            "name": "API Reliability Upgrade",
            "description": "Improve validation, error handling, and database query performance.",
        },
        {
            # Intentionally kept empty to test the zero-task project edge case.
            "name": "Quarterly Security Audit",
            "description": "Upcoming review of access controls and dependency updates.",
        },
    ]

    projects_by_name: dict[str, Project] = {}
    created_count = 0

    for data in sample_projects:
        existing = db.scalar(select(Project).where(Project.name == data["name"]))
        if existing is not None:
            projects_by_name[data["name"]] = existing
            continue

        project = Project(company_id=company_id, **data)
        db.add(project)
        db.flush()
        projects_by_name[data["name"]] = project
        created_count += 1

    return projects_by_name, created_count


def seed_tasks_and_activities(
    db: Session,
    projects: dict[str, Project],
    employees: dict[str, Employee],
    today: date,
) -> tuple[int, int]:
    """Insert sample tasks (and initial activity logs only for new tasks)."""
    sample_tasks = [
        {
            "project": "Internal Portal Redesign",
            "assigned_email": "priya.nair@example.com",
            "title": "Build responsive navigation bar",
            "description": "Create header links for Dashboard, Projects, and Employees.",
            "status": TaskStatus.IN_PROGRESS,
            "priority": TaskPriority.HIGH,
            "due_date": today - timedelta(days=3),
            "extra_activities": [
                (TaskActivityAction.STATUS_CHANGED, TaskStatus.TODO.value, TaskStatus.IN_PROGRESS.value),
            ],
        },
        {
            "project": "Internal Portal Redesign",
            "assigned_email": "rohan.verma@example.com",
            "title": "Write smoke tests for dashboard",
            "description": "Verify counts and empty states render properly in the browser.",
            "status": TaskStatus.TODO,
            "priority": TaskPriority.MEDIUM,
            "due_date": today + timedelta(days=5),
            "extra_activities": [],
        },
        {
            "project": "Internal Portal Redesign",
            "assigned_email": "priya.nair@example.com",
            "title": "Finalize CSS color tokens",
            "description": "Define shared spacing, borders, and status badge colors.",
            "status": TaskStatus.COMPLETED,
            "priority": TaskPriority.LOW,
            "due_date": today - timedelta(days=2),
            "extra_activities": [],
        },
        {
            "project": "Internal Portal Redesign",
            "assigned_email": None,
            "title": "Collect feedback from HR team",
            "description": "Ask HR users to review the new portal menu wording.",
            "status": TaskStatus.TODO,
            "priority": TaskPriority.LOW,
            "due_date": None,
            "extra_activities": [],
        },
        {
            "project": "API Reliability Upgrade",
            "assigned_email": "aarav.sharma@example.com",
            "title": "Add indexes on task filters",
            "description": "Ensure project_id, assigned_to, and status queries stay fast.",
            "status": TaskStatus.COMPLETED,
            "priority": TaskPriority.HIGH,
            "due_date": today,
            "extra_activities": [
                (TaskActivityAction.REASSIGNED, "Unassigned", "Aarav Sharma"),
            ],
        },
        {
            "project": "API Reliability Upgrade",
            "assigned_email": "aarav.sharma@example.com",
            "title": "Standardize 404 and 409 responses",
            "description": "Return clear JSON error details when records are missing or duplicated.",
            "status": TaskStatus.IN_PROGRESS,
            "priority": TaskPriority.HIGH,
            "due_date": today + timedelta(days=2),
            "extra_activities": [],
        },
        {
            "project": "API Reliability Upgrade",
            "assigned_email": "meera.iyer@example.com",
            "title": "Set up staging database backup",
            "description": "Draft a simple pg_dump command for the Ubuntu VM.",
            "status": TaskStatus.TODO,
            "priority": TaskPriority.MEDIUM,
            "due_date": today + timedelta(days=10),
            "extra_activities": [],
        },
        {
            "project": "API Reliability Upgrade",
            "assigned_email": None,
            "title": "Document API error codes",
            "description": "List common 404, 409, and 422 cases for the README.",
            "status": TaskStatus.TODO,
            "priority": TaskPriority.LOW,
            "due_date": today + timedelta(days=14),
            "extra_activities": [],
        },
    ]

    created_tasks = 0
    created_activities = 0

    for data in sample_tasks:
        project = projects[data["project"]]
        existing = db.scalar(
            select(Task).where(
                Task.project_id == project.id,
                Task.title == data["title"],
            )
        )
        if existing is not None:
            continue

        existing_in_col = list(
            db.scalars(
                select(Task.position).where(
                    Task.project_id == project.id,
                    Task.status == data["status"],
                )
            ).all()
        )
        next_pos = (max(existing_in_col) + 1) if existing_in_col else 0

        assignee = employees[data["assigned_email"]] if data["assigned_email"] else None
        task = Task(
            project_id=project.id,
            assigned_to=assignee.id if assignee else None,
            title=data["title"],
            description=data["description"],
            status=data["status"],
            priority=data["priority"],
            position=next_pos,
            due_date=data["due_date"],
        )
        db.add(task)
        db.flush()
        created_tasks += 1

        db.add(
            TaskActivity(
                task_id=task.id,
                action=TaskActivityAction.CREATED,
                old_value=None,
                new_value=task.title,
            )
        )
        created_activities += 1

        for action, old_value, new_value in data["extra_activities"]:
            db.add(
                TaskActivity(
                    task_id=task.id,
                    action=action,
                    old_value=old_value,
                    new_value=new_value,
                )
            )
            created_activities += 1

    return created_tasks, created_activities


# All inserts run in one transaction, so an error saves nothing.
def main() -> None:
    demo_password = get_settings().require_demo_password()
    demo_password_hash = hash_password(demo_password)
    today = get_today_ist()
    with SessionLocal() as db:
        try:
            default_company = get_or_create_default_company(db)
            employees, new_employees = seed_employees(db, demo_password_hash, default_company.id)
            projects, new_projects = seed_projects(db, default_company.id)
            new_tasks, new_activities = seed_tasks_and_activities(db, projects, employees, today)
            db.commit()
        except Exception:
            db.rollback()
            raise

    print(
        f"Seed complete (today IST: {today}): "
        f"added {new_employees} employees, "
        f"{new_projects} projects, "
        f"{new_tasks} tasks, "
        f"{new_activities} task_activities."
    )


if __name__ == "__main__":
    main()
