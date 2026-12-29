from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.dates import get_today_ist
from app.core.security import hash_password
from app.models import Employee, Project, Task, TaskPriority, TaskStatus


def _seed_filter_data(db_session: Session) -> tuple[Project, Project, Employee, Employee]:
    """Insert predictable data directly into the test database for filter/sort tests."""
    from app.repositories.company_repository import CompanyRepository

    company = CompanyRepository(db_session).get_or_create_default()
    p1 = Project(company_id=company.id, name="Alpha", description="First project")
    p2 = Project(company_id=company.id, name="Empty Beta", description="No tasks here")
    pw_hash = hash_password("Password123")
    e1 = Employee(
        company_id=company.id,
        name="Aarav",
        username="aarav",
        email="aarav@example.com",
        role="Backend",
        password_hash=pw_hash,
    )
    e2 = Employee(
        company_id=company.id,
        name="Priya",
        username="priya",
        email="priya@example.com",
        role="Frontend",
        password_hash=pw_hash,
    )
    db_session.add_all([p1, p2, e1, e2])
    db_session.flush()

    today = get_today_ist()
    base_time = datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc)

    tasks = [
        Task(
            project_id=p1.id,
            assigned_to=e1.id,
            title="Fix API retry",
            description="Handle timeout errors cleanly",
            status=TaskStatus.TODO,
            priority=TaskPriority.HIGH,
            due_date=today + timedelta(days=5),
            created_at=base_time,
        ),
        Task(
            project_id=p1.id,
            assigned_to=e1.id,
            title="Design banner",
            description="Update api docs banner 100% ready",
            status=TaskStatus.IN_PROGRESS,
            priority=TaskPriority.LOW,
            due_date=today + timedelta(days=2),
            created_at=base_time + timedelta(hours=1),
        ),
        Task(
            project_id=p1.id,
            assigned_to=e2.id,
            title="Build navbar",
            description="Responsive links and menu",
            status=TaskStatus.IN_PROGRESS,
            priority=TaskPriority.MEDIUM,
            due_date=None,
            created_at=base_time + timedelta(hours=2),
        ),
        Task(
            project_id=p1.id,
            assigned_to=None,
            title="Archive old notes",
            description="Cleanup wiki pages",
            status=TaskStatus.COMPLETED,
            priority=TaskPriority.HIGH,
            due_date=today + timedelta(days=1),
            created_at=base_time + timedelta(hours=3),
        ),
    ]
    db_session.add_all(tasks)
    db_session.commit()
    return p1, p2, e1, e2


def test_filter_by_status_and_employee_and_unassigned(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    p1, p2, e1, _e2 = _seed_filter_data(db_session)

    in_progress = auth_client.get("/api/tasks", params={"status": "In Progress"})
    assert in_progress.status_code == 200
    assert {t["title"] for t in in_progress.json()} == {"Design banner", "Build navbar"}

    aarav_tasks = auth_client.get(f"/api/projects/{p1.id}/tasks", params={"assigned_to": e1.id})
    assert aarav_tasks.status_code == 200
    assert {t["title"] for t in aarav_tasks.json()} == {"Fix API retry", "Design banner"}

    unassigned = auth_client.get("/api/tasks", params={"unassigned": True})
    assert unassigned.status_code == 200
    assert [t["title"] for t in unassigned.json()] == ["Archive old notes"]

    empty_resp = auth_client.get(
        f"/api/projects/{p2.id}/tasks",
        params={"status": "Todo", "search": "anything"},
    )
    assert empty_resp.status_code == 200
    assert empty_resp.json() == []


def test_search_title_description_and_escape_wildcards(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    _seed_filter_data(db_session)

    api_resp = auth_client.get("/api/tasks", params={"search": "  api  "})
    assert api_resp.status_code == 200
    assert {t["title"] for t in api_resp.json()} == {"Fix API retry", "Design banner"}

    blank_resp = auth_client.get("/api/tasks", params={"search": "   "})
    assert blank_resp.status_code == 200
    assert len(blank_resp.json()) == 4

    percent_resp = auth_client.get("/api/tasks", params={"search": "100%"})
    assert percent_resp.status_code == 200
    assert [t["title"] for t in percent_resp.json()] == ["Design banner"]

    none_resp = auth_client.get("/api/tasks", params={"search": "does-not-exist"})
    assert none_resp.status_code == 200
    assert none_resp.json() == []


def test_sort_by_created_priority_and_due_date(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    _seed_filter_data(db_session)

    created_desc = auth_client.get("/api/tasks", params={"sort_by": "created_at", "sort_order": "desc"})
    assert [t["title"] for t in created_desc.json()] == [
        "Archive old notes",
        "Build navbar",
        "Design banner",
        "Fix API retry",
    ]

    priority_asc = auth_client.get("/api/tasks", params={"sort_by": "priority", "sort_order": "asc"})
    assert [t["priority"] for t in priority_asc.json()] == ["Low", "Medium", "High", "High"]

    priority_desc = auth_client.get("/api/tasks", params={"sort_by": "priority", "sort_order": "desc"})
    assert [t["priority"] for t in priority_desc.json()] == ["High", "High", "Medium", "Low"]

    due_asc = auth_client.get("/api/tasks", params={"sort_by": "due_date", "sort_order": "asc"})
    assert [t["title"] for t in due_asc.json()] == [
        "Archive old notes",
        "Design banner",
        "Fix API retry",
        "Build navbar",
    ]

    due_desc = auth_client.get("/api/tasks", params={"sort_by": "due_date", "sort_order": "desc"})
    assert [t["title"] for t in due_desc.json()] == [
        "Fix API retry",
        "Design banner",
        "Archive old notes",
        "Build navbar",
    ]


def test_combined_filters_search_and_sort(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    p1, _p2, e1, _e2 = _seed_filter_data(db_session)

    resp = auth_client.get(
        f"/api/projects/{p1.id}/tasks",
        params={
            "status": "In Progress",
            "assigned_to": e1.id,
            "search": "api",
            "sort_by": "priority",
            "sort_order": "desc",
        },
    )
    assert resp.status_code == 200
    assert [t["title"] for t in resp.json()] == ["Design banner"]

    all_resp = auth_client.get(
        "/api/tasks",
        params={
            "project_id": p1.id,
            "assigned_to": e1.id,
            "search": "api",
            "sort_by": "priority",
            "sort_order": "desc",
        },
    )
    assert all_resp.status_code == 200
    assert [t["title"] for t in all_resp.json()] == ["Fix API retry", "Design banner"]


def test_filter_and_sort_validation_errors(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    _p1, _p2, e1, _e2 = _seed_filter_data(db_session)

    assert auth_client.get("/api/tasks", params={"status": "Invalid"}).status_code == 422
    assert auth_client.get("/api/tasks", params={"sort_by": "title"}).status_code == 422
    assert auth_client.get("/api/tasks", params={"sort_order": "sideways"}).status_code == 422

    conflict = auth_client.get(
        "/api/tasks",
        params={"assigned_to": e1.id, "unassigned": True},
    )
    assert conflict.status_code == 422
    assert "both" in conflict.json()["detail"].lower()
