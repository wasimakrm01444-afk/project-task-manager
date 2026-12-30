import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models import Employee, Project, Task, TaskPriority, TaskStatus
from create_admin import create_admin


def _setup_world(db_session: Session, emp: Employee) -> tuple[Project, Employee, Task, Task, Task]:
    other = Employee(
        company_id=emp.company_id,
        name="Other Worker",
        username="otherworker",
        email="other@example.com",
        role="Developer",
        is_admin=False,
        password_hash=hash_password("Password123"),
    )
    project = Project(
        company_id=emp.company_id,
        name="Roles Project",
        description="RBAC test project",
    )
    db_session.add_all([other, project])
    db_session.flush()

    own_task = Task(
        project_id=project.id,
        assigned_to=emp.id,
        title="My task",
        description="",
        status=TaskStatus.TODO,
        priority=TaskPriority.MEDIUM,
    )
    other_task = Task(
        project_id=project.id,
        assigned_to=other.id,
        title="Someone else task",
        description="",
        status=TaskStatus.TODO,
        priority=TaskPriority.HIGH,
    )
    unassigned_task = Task(
        project_id=project.id,
        assigned_to=None,
        title="Unassigned task",
        description="",
        status=TaskStatus.TODO,
        priority=TaskPriority.LOW,
    )
    db_session.add_all([own_task, other_task, unassigned_task])
    db_session.commit()
    return project, other, own_task, other_task, unassigned_task


def test_create_admin_script_is_idempotent_and_validates_password(
    db_session: Session,
    monkeypatch,
) -> None:
    monkeypatch.setenv("ADMIN_PASSWORD", "short")
    get_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="ADMIN_PASSWORD"):
            create_admin(db=db_session)
    finally:
        get_settings.cache_clear()

    monkeypatch.setenv("ADMIN_PASSWORD", "StrongAdminPass123")
    get_settings.cache_clear()
    try:
        admin1, created1 = create_admin(db=db_session)
        assert created1 is True
        assert admin1.username == "admin"
        assert admin1.is_admin is True

        admin2, created2 = create_admin(db=db_session)
        assert created2 is False
        assert admin2.id == admin1.id
    finally:
        get_settings.cache_clear()


def test_no_api_can_set_is_admin(auth_client: TestClient) -> None:
    resp = auth_client.post(
        "/api/employees",
        json={
            "name": "Sneaky User",
            "username": "sneaky",
            "email": "sneaky@example.com",
            "role": "Developer",
            "password": "Password123",
            "is_admin": True,
        },
    )
    assert resp.status_code == 201
    assert resp.json()["is_admin"] is False


def test_employee_gets_403_on_admin_only_endpoints(
    employee_client: TestClient,
    test_user: Employee,
    db_session: Session,
) -> None:
    project, _other, own_task, _other_task, _unassigned = _setup_world(db_session, test_user)

    assert employee_client.get("/api/dashboard").status_code == 403
    assert employee_client.get("/api/progress").status_code == 403

    assert employee_client.post("/api/projects", json={"name": "Nope", "description": "No"}).status_code == 403
    assert employee_client.patch(f"/api/projects/{project.id}", json={"name": "Nope"}).status_code == 403
    assert employee_client.delete(f"/api/projects/{project.id}").status_code == 403

    assert employee_client.post("/api/tasks", json={"project_id": project.id, "title": "Nope"}).status_code == 403
    assert employee_client.delete(f"/api/tasks/{own_task.id}").status_code == 403
    assert employee_client.post(f"/api/tasks/{own_task.id}/remind").status_code == 403

    assert employee_client.get(f"/api/employees/{test_user.id}").status_code == 403
    assert employee_client.post(
        "/api/employees",
        json={
            "name": "Blocked",
            "username": "blocked",
            "email": "blocked@example.com",
            "role": "Dev",
            "password": "Password123",
        },
    ).status_code == 403
    assert employee_client.post(
        f"/api/employees/{test_user.id}/alert",
        json={"message": "Nope"},
    ).status_code == 403


def test_employee_can_view_pages_and_gets_restricted_employee_list(
    employee_client: TestClient,
    admin_user: Employee,
    test_user: Employee,
    db_session: Session,
) -> None:
    project, _other, _own, _other_task, _unassigned = _setup_world(db_session, test_user)

    assert employee_client.get("/api/dashboard/me").status_code == 200
    assert employee_client.get("/api/projects").status_code == 200
    assert employee_client.get(f"/api/projects/{project.id}").status_code == 200
    assert employee_client.get(f"/api/projects/{project.id}/tasks").status_code == 200
    assert employee_client.get("/api/tasks").status_code == 200

    emp_resp = employee_client.get("/api/employees")
    assert emp_resp.status_code == 200
    rows = emp_resp.json()
    assert len(rows) == 2
    for row in rows:
        assert set(row.keys()) == {"id", "name", "role"}
        assert row["id"] != admin_user.id


def test_employee_can_only_change_status_of_own_tasks(
    employee_client: TestClient,
    test_user: Employee,
    db_session: Session,
) -> None:
    _project, other, own_task, other_task, unassigned_task = _setup_world(db_session, test_user)

    # Allowed: change status on own task.
    ok_resp = employee_client.patch(
        f"/api/tasks/{own_task.id}",
        json={"status": "In Progress"},
    )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["status"] == "In Progress"

    # Forbidden: edit any other field on own task.
    for payload in (
        {"title": "Hacked"},
        {"description": "Hacked"},
        {"priority": "High"},
        {"assigned_to": other.id},
        {"due_date": None},
        {"status": "Completed", "title": "Sneaky"},
    ):
        assert employee_client.patch(f"/api/tasks/{own_task.id}", json=payload).status_code == 403

    # Forbidden: change status on someone else's or unassigned task.
    assert employee_client.patch(f"/api/tasks/{other_task.id}", json={"status": "Completed"}).status_code == 403
    assert employee_client.patch(f"/api/tasks/{unassigned_task.id}", json={"status": "Completed"}).status_code == 403


def test_admin_cannot_be_assigned_tasks_and_is_excluded_from_summaries(
    auth_client: TestClient,
    admin_user: Employee,
    test_user: Employee,
    db_session: Session,
) -> None:
    project, _other, own_task, _other_task, _unassigned = _setup_world(db_session, test_user)

    # Cannot create task assigned to admin.
    bad_create = auth_client.post(
        "/api/tasks",
        json={
            "project_id": project.id,
            "assigned_to": admin_user.id,
            "title": "Admin task",
        },
    )
    assert bad_create.status_code == 422
    assert "admin" in bad_create.json()["detail"].lower()

    # Cannot reassign existing task to admin.
    bad_assign = auth_client.patch(
        f"/api/tasks/{own_task.id}",
        json={"assigned_to": admin_user.id},
    )
    assert bad_assign.status_code == 422

    # Admin excluded from employee list, dashboard, and progress.
    emp_ids = [e["id"] for e in auth_client.get("/api/employees").json()]
    assert admin_user.id not in emp_ids

    dash_ids = [e["employee_id"] for e in auth_client.get("/api/dashboard").json()["tasks_per_employee"]]
    assert admin_user.id not in dash_ids

    prog_ids = [e["employee_id"] for e in auth_client.get("/api/progress").json()["per_employee"]]
    assert admin_user.id not in prog_ids


def test_employee_my_dashboard_returns_only_own_tasks_overdue_first(
    employee_client: TestClient,
    test_user: Employee,
    db_session: Session,
) -> None:
    from datetime import timedelta
    from app.core.dates import get_today_ist

    today = get_today_ist()
    other = Employee(
        company_id=test_user.company_id,
        name="Other Person",
        username="otherperson",
        email="otherperson@example.com",
        role="QA",
        is_admin=False,
        password_hash=hash_password("Password123"),
    )
    project = Project(
        company_id=test_user.company_id,
        name="My Dash Project",
        description="Demo",
    )
    db_session.add_all([other, project])
    db_session.flush()

    t_due_soon = Task(
        project_id=project.id,
        assigned_to=test_user.id,
        title="Due soon task",
        description="",
        status=TaskStatus.TODO,
        priority=TaskPriority.MEDIUM,
        due_date=today + timedelta(days=1),
    )
    t_overdue = Task(
        project_id=project.id,
        assigned_to=test_user.id,
        title="Overdue task",
        description="",
        status=TaskStatus.IN_PROGRESS,
        priority=TaskPriority.HIGH,
        due_date=today - timedelta(days=2),
    )
    t_done_late = Task(
        project_id=project.id,
        assigned_to=test_user.id,
        title="Completed late",
        description="",
        status=TaskStatus.COMPLETED,
        priority=TaskPriority.LOW,
        due_date=today - timedelta(days=3),
    )
    t_other = Task(
        project_id=project.id,
        assigned_to=other.id,
        title="Other person task",
        description="",
        status=TaskStatus.TODO,
        priority=TaskPriority.HIGH,
        due_date=today - timedelta(days=5),
    )
    db_session.add_all([t_due_soon, t_overdue, t_done_late, t_other])
    db_session.commit()

    # Passing another employee_id in query must be ignored.
    resp = employee_client.get("/api/dashboard/me", params={"employee_id": other.id})
    assert resp.status_code == 200
    body = resp.json()

    assert body["total_tasks"] == 3
    assert body["status_counts"] == {"todo": 1, "in_progress": 1, "review": 0, "completed": 1}
    assert body["overdue_tasks"] == 1
    assert body["due_soon_tasks"] == 1
    assert [t["title"] for t in body["tasks"]] == [
        "Overdue task",
        "Completed late",
        "Due soon task",
    ]
    assert body["tasks"][0]["project_name"] == "My Dash Project"
    assert body["tasks"][0]["is_overdue"] is True
    assert body["tasks"][2]["is_due_soon"] is True

