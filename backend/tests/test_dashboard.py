from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.dates import get_today_ist
from app.core.security import hash_password
from app.models import Employee, Project, Task, TaskPriority, TaskStatus


def test_dashboard_empty_projects_and_tasks(
    auth_client: TestClient,
    test_user: Employee,
) -> None:
    resp = auth_client.get("/api/dashboard")
    assert resp.status_code == 200
    assert resp.json() == {
        "total_projects": 0,
        "total_tasks": 0,
        "status_counts": {
            "todo": 0,
            "in_progress": 0,
            "review": 0,
            "completed": 0,
        },
        "overdue_tasks": 0,
        "tasks_per_employee": [
            {"employee_id": test_user.id, "name": test_user.name, "task_count": 0},
            {"employee_id": None, "name": "Unassigned", "task_count": 0},
        ],
    }


def test_dashboard_counts_overdue_and_zero_task_employee(
    auth_client: TestClient,
    test_user: Employee,
    db_session: Session,
) -> None:
    today = get_today_ist()
    pw_hash = hash_password("Password123")

    p1 = Project(company_id=test_user.company_id, name="Active Project", description="Has tasks")
    p2 = Project(company_id=test_user.company_id, name="Empty Project", description="No tasks")
    e1 = Employee(
        company_id=test_user.company_id,
        name="Aarav",
        username="aarav",
        email="aarav@example.com",
        role="Backend",
        password_hash=pw_hash,
    )
    e2 = Employee(
        company_id=test_user.company_id,
        name="Priya",
        username="priya",
        email="priya@example.com",
        role="Frontend",
        password_hash=pw_hash,
    )
    db_session.add_all([p1, p2, e1, e2])
    db_session.flush()

    db_session.add_all(
        [
            Task(
                project_id=p1.id,
                assigned_to=e1.id,
                title="Overdue todo",
                description="",
                status=TaskStatus.TODO,
                priority=TaskPriority.HIGH,
                due_date=today - timedelta(days=2),
            ),
            Task(
                project_id=p1.id,
                assigned_to=e1.id,
                title="Overdue in progress",
                description="",
                status=TaskStatus.IN_PROGRESS,
                priority=TaskPriority.MEDIUM,
                due_date=today - timedelta(days=1),
            ),
            Task(
                project_id=p1.id,
                assigned_to=None,
                title="Done late",
                description="",
                status=TaskStatus.COMPLETED,
                priority=TaskPriority.LOW,
                due_date=today - timedelta(days=3),
            ),
            Task(
                project_id=p1.id,
                assigned_to=None,
                title="Due today",
                description="",
                status=TaskStatus.TODO,
                priority=TaskPriority.MEDIUM,
                due_date=today,
            ),
        ]
    )
    db_session.commit()

    resp = auth_client.get("/api/dashboard")
    assert resp.status_code == 200
    assert resp.json() == {
        "total_projects": 2,
        "total_tasks": 4,
        "status_counts": {
            "todo": 2,
            "in_progress": 1,
            "review": 0,
            "completed": 1,
        },
        "overdue_tasks": 2,
        "tasks_per_employee": [
            {"employee_id": test_user.id, "name": test_user.name, "task_count": 0},
            {"employee_id": e1.id, "name": "Aarav", "task_count": 2},
            {"employee_id": e2.id, "name": "Priya", "task_count": 0},
            {"employee_id": None, "name": "Unassigned", "task_count": 2},
        ],
    }
