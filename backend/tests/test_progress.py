from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.dates import get_today_ist
from app.core.security import hash_password
from app.models import Employee, Project, Task, TaskPriority, TaskStatus


def test_progress_requires_login(client: TestClient) -> None:
    assert client.get("/api/progress").status_code == 401


def test_completed_at_is_set_preserved_and_cleared(auth_client: TestClient) -> None:
    project = auth_client.post(
        "/api/projects",
        json={"name": "Tracking", "description": "Test completed_at"},
    ).json()

    # Creating a Todo task keeps completed_at=None.
    todo_task = auth_client.post(
        "/api/tasks",
        json={"project_id": project["id"], "title": "First task"},
    ).json()
    assert todo_task["completed_at"] is None

    # Moving to Completed sets completed_at.
    completed = auth_client.patch(
        f"/api/tasks/{todo_task['id']}",
        json={"status": "Completed"},
    ).json()
    assert completed["completed_at"] is not None
    original_completed_at = completed["completed_at"]

    # Editing title while already Completed keeps original completed_at.
    edited = auth_client.patch(
        f"/api/tasks/{todo_task['id']}",
        json={"title": "First task (edited)"},
    ).json()
    assert edited["completed_at"] == original_completed_at

    # Reopening clears completed_at.
    reopened = auth_client.patch(
        f"/api/tasks/{todo_task['id']}",
        json={"status": "In Progress"},
    ).json()
    assert reopened["completed_at"] is None

    # Creating directly as Completed sets completed_at right away.
    done_on_create = auth_client.post(
        "/api/tasks",
        json={
            "project_id": project["id"],
            "title": "Already done",
            "status": "Completed",
        },
    ).json()
    assert done_on_create["completed_at"] is not None


def test_progress_empty_data(auth_client: TestClient, test_user: Employee) -> None:
    resp = auth_client.get("/api/progress")
    assert resp.status_code == 200
    body = resp.json()

    assert len(body["weekly"]) == 8
    assert len(body["monthly"]) == 6
    assert body["status_counts"] == {"todo": 0, "in_progress": 0, "review": 0, "completed": 0}
    assert all(b["created"] == 0 and b["completed"] == 0 for b in body["weekly"])
    assert all(b["created"] == 0 and b["completed"] == 0 for b in body["monthly"])
    assert body["per_employee"] == [
        {
            "employee_id": test_user.id,
            "name": test_user.name,
            "total": 0,
            "completed": 0,
            "review": 0,
            "in_progress": 0,
            "todo": 0,
            "overdue": 0,
        },
        {
            "employee_id": None,
            "name": "Unassigned",
            "total": 0,
            "completed": 0,
            "review": 0,
            "in_progress": 0,
            "todo": 0,
            "overdue": 0,
        },
    ]


def test_progress_weekly_monthly_ist_and_per_employee(
    auth_client: TestClient,
    test_user: Employee,
    db_session: Session,
) -> None:
    ist = ZoneInfo("Asia/Kolkata")
    today_ist = get_today_ist()
    week_start_ist = today_ist - timedelta(days=today_ist.weekday())

    # 00:30 IST today (which is the previous day in UTC!) must still count in THIS week/month IST.
    early_today_ist = datetime(
        today_ist.year,
        today_ist.month,
        today_ist.day,
        0,
        30,
        tzinfo=ist,
    ).astimezone(timezone.utc)
    last_week_ist = datetime(
        week_start_ist.year,
        week_start_ist.month,
        week_start_ist.day,
        12,
        0,
        tzinfo=ist,
    ) - timedelta(days=3)

    project = Project(company_id=test_user.company_id, name="Progress Demo", description="Demo")
    zero_emp = Employee(
        company_id=test_user.company_id,
        name="Zero Worker",
        username="zeroworker",
        email="zero@example.com",
        role="QA",
        password_hash=hash_password("Password123"),
    )
    db_session.add_all([project, zero_emp])
    db_session.flush()

    db_session.add_all(
        [
            Task(
                project_id=project.id,
                assigned_to=test_user.id,
                title="Completed this week",
                description="",
                status=TaskStatus.COMPLETED,
                priority=TaskPriority.HIGH,
                due_date=today_ist - timedelta(days=5),
                created_at=last_week_ist.astimezone(timezone.utc),
                completed_at=early_today_ist,
            ),
            Task(
                project_id=project.id,
                assigned_to=test_user.id,
                title="Overdue in progress",
                description="",
                status=TaskStatus.IN_PROGRESS,
                priority=TaskPriority.MEDIUM,
                due_date=today_ist - timedelta(days=2),
                created_at=early_today_ist,
                completed_at=None,
            ),
            Task(
                project_id=project.id,
                assigned_to=None,
                title="Unassigned todo",
                description="",
                status=TaskStatus.TODO,
                priority=TaskPriority.LOW,
                due_date=today_ist + timedelta(days=3),
                created_at=early_today_ist,
                completed_at=None,
            ),
        ]
    )
    db_session.commit()

    resp = auth_client.get("/api/progress")
    assert resp.status_code == 200
    body = resp.json()

    current_week = body["weekly"][-1]
    previous_week = body["weekly"][-2]
    assert current_week["created"] == 2
    assert current_week["completed"] == 1
    assert previous_week["created"] == 1
    assert previous_week["completed"] == 0

    current_month = body["monthly"][-1]
    assert current_month["completed"] == 1
    assert sum(m["created"] for m in body["monthly"]) == 3
    assert body["status_counts"] == {"todo": 1, "in_progress": 1, "review": 0, "completed": 1}

    by_name = {row["name"]: row for row in body["per_employee"]}
    assert by_name[test_user.name] == {
        "employee_id": test_user.id,
        "name": test_user.name,
        "total": 2,
        "completed": 1,
        "review": 0,
        "in_progress": 1,
        "todo": 0,
        "overdue": 1,
    }
    assert by_name["Zero Worker"] == {
        "employee_id": zero_emp.id,
        "name": "Zero Worker",
        "total": 0,
        "completed": 0,
        "review": 0,
        "in_progress": 0,
        "todo": 0,
        "overdue": 0,
    }
    assert by_name["Unassigned"] == {
        "employee_id": None,
        "name": "Unassigned",
        "total": 1,
        "completed": 0,
        "review": 0,
        "in_progress": 0,
        "todo": 1,
        "overdue": 0,
    }
