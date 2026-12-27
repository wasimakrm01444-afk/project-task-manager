from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.dates import get_today_ist
from app.models import Employee, Project, Task, TaskPriority, TaskStatus


def test_dashboard_empty_database(client: TestClient) -> None:
    resp = client.get("/api/dashboard")
    assert resp.status_code == 200
    assert resp.json() == {
        "total_projects": 0,
        "total_tasks": 0,
        "status_counts": {
            "todo": 0,
            "in_progress": 0,
            "completed": 0,
        },
        "overdue_tasks": 0,
        "tasks_per_employee": [
            {"employee_id": None, "name": "Unassigned", "task_count": 0},
        ],
    }


def test_dashboard_counts_overdue_and_zero_task_employee(
    client: TestClient,
    db_session: Session,
) -> None:
    today = get_today_ist()

    p1 = Project(name="Active Project", description="Has tasks")
    p2 = Project(name="Empty Project", description="No tasks")
    e1 = Employee(name="Aarav", email="aarav@example.com", role="Backend")
    e2 = Employee(name="Priya", email="priya@example.com", role="Frontend")
    db_session.add_all([p1, p2, e1, e2])
    db_session.flush()

    db_session.add_all(
        [
            # Overdue Todo
            Task(
                project_id=p1.id,
                assigned_to=e1.id,
                title="Overdue todo",
                description="",
                status=TaskStatus.TODO,
                priority=TaskPriority.HIGH,
                due_date=today - timedelta(days=2),
            ),
            # Overdue In Progress
            Task(
                project_id=p1.id,
                assigned_to=e1.id,
                title="Overdue in progress",
                description="",
                status=TaskStatus.IN_PROGRESS,
                priority=TaskPriority.MEDIUM,
                due_date=today - timedelta(days=1),
            ),
            # Past-due Completed -> must NOT count as overdue
            Task(
                project_id=p1.id,
                assigned_to=None,
                title="Done late",
                description="",
                status=TaskStatus.COMPLETED,
                priority=TaskPriority.LOW,
                due_date=today - timedelta(days=3),
            ),
            # Due today -> must NOT count as overdue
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

    resp = client.get("/api/dashboard")
    assert resp.status_code == 200
    assert resp.json() == {
        "total_projects": 2,
        "total_tasks": 4,
        "status_counts": {
            "todo": 2,
            "in_progress": 1,
            "completed": 1,
        },
        "overdue_tasks": 2,
        "tasks_per_employee": [
            {"employee_id": e1.id, "name": "Aarav", "task_count": 2},
            {"employee_id": e2.id, "name": "Priya", "task_count": 0},
            {"employee_id": None, "name": "Unassigned", "task_count": 2},
        ],
    }
