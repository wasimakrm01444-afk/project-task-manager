from collections.abc import Generator
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dates import get_today_ist
from app.core.security import hash_password
from app.main import app
from app.models import Company, Employee, Project, Task, TaskPriority, TaskStatus


def _login_client(db_session: Session, username: str, password: str) -> TestClient:
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    return client


def _seed_two_companies(db_session: Session):
    today = get_today_ist()
    comp_a = Company(name="Archive Alpha")
    comp_b = Company(name="Archive Beta")
    db_session.add_all([comp_a, comp_b])
    db_session.flush()

    admin_a = Employee(
        company_id=comp_a.id,
        name="Admin A",
        username="arc_admin_a",
        email="arc_admin_a@example.com",
        role="Admin",
        is_admin=True,
        is_super_admin=False,
        password_hash=hash_password("PassAlpha123"),
    )
    emp_a = Employee(
        company_id=comp_a.id,
        name="Alice A",
        username="arc_alice_a",
        email="arc_alice_a@example.com",
        role="Developer",
        is_admin=False,
        is_super_admin=False,
        password_hash=hash_password("PassAlpha123"),
    )
    emp_b = Employee(
        company_id=comp_b.id,
        name="Bob B",
        username="arc_bob_b",
        email="arc_bob_b@example.com",
        role="Developer",
        is_admin=False,
        is_super_admin=False,
        password_hash=hash_password("PassBeta123"),
    )
    proj_a = Project(company_id=comp_a.id, name="Alpha Project", description="A")
    proj_b = Project(company_id=comp_b.id, name="Beta Project", description="B")
    db_session.add_all([admin_a, emp_a, emp_b, proj_a, proj_b])
    db_session.flush()

    overdue_task = Task(
        project_id=proj_a.id,
        assigned_to=emp_a.id,
        title="Overdue alpha task",
        description="",
        status=TaskStatus.IN_PROGRESS,
        priority=TaskPriority.HIGH,
        position=0,
        due_date=today - timedelta(days=2),
    )
    due_soon_unassigned = Task(
        project_id=proj_a.id,
        assigned_to=None,
        title="Unassigned alpha task",
        description="",
        status=TaskStatus.REVIEW,
        priority=TaskPriority.MEDIUM,
        position=0,
        due_date=today + timedelta(days=1),
    )
    beta_task = Task(
        project_id=proj_b.id,
        assigned_to=emp_b.id,
        title="Beta task",
        description="",
        status=TaskStatus.TODO,
        priority=TaskPriority.LOW,
        position=0,
    )
    db_session.add_all([overdue_task, due_soon_unassigned, beta_task])
    db_session.commit()
    return comp_a, comp_b, admin_a, emp_a, emp_b, proj_a, proj_b, overdue_task, due_soon_unassigned, beta_task


def test_archive_restore_lifecycle_and_409_rules(db_session: Session) -> None:
    _ca, _cb, admin_a, _emp_a, _emp_b, proj_a, _proj_b, task_a, _unassigned, _tb = _seed_two_companies(
        db_session
    )
    admin_client = _login_client(db_session, "arc_admin_a", "PassAlpha123")
    emp_client = _login_client(db_session, "arc_alice_a", "PassAlpha123")
    try:
        # Cannot restore an active project -> 409.
        assert admin_client.post(f"/api/projects/{proj_a.id}/restore").status_code == 409

        # Archive project -> sets archived_at, archived_by, archived_by_name.
        arch_resp = admin_client.post(f"/api/projects/{proj_a.id}/archive")
        assert arch_resp.status_code == 200
        archived = arch_resp.json()
        assert archived["is_archived"] is True
        assert archived["archived_at"] is not None
        assert archived["archived_by"] == admin_a.id
        assert archived["archived_by_name"] == admin_a.name

        # Double archive -> 409.
        assert admin_client.post(f"/api/projects/{proj_a.id}/archive").status_code == 409

        # Hidden from active list, visible in archived list.
        assert admin_client.get("/api/projects").json() == []
        archived_list = admin_client.get("/api/projects?archived=true").json()
        assert [p["id"] for p in archived_list] == [proj_a.id]
        assert archived_list[0]["archived_by_name"] == admin_a.name

        # Read-only view still works and retains tasks (never deleted).
        detail = admin_client.get(f"/api/projects/{proj_a.id}")
        assert detail.status_code == 200
        assert detail.json()["is_archived"] is True
        proj_tasks = admin_client.get(f"/api/projects/{proj_a.id}/tasks").json()
        assert len(proj_tasks) == 2

        # All writes on archived project and its tasks return 409.
        assert admin_client.patch(f"/api/projects/{proj_a.id}", json={"name": "Edited"}).status_code == 409
        assert admin_client.delete(f"/api/projects/{proj_a.id}").status_code == 409
        assert admin_client.post(
            "/api/tasks",
            json={"project_id": proj_a.id, "title": "Blocked new task"},
        ).status_code == 409
        assert admin_client.patch(f"/api/tasks/{task_a.id}", json={"title": "Nope"}).status_code == 409
        assert emp_client.patch(f"/api/tasks/{task_a.id}", json={"status": "Completed"}).status_code == 409
        assert admin_client.patch(
            f"/api/tasks/{task_a.id}/move",
            json={"status": "Completed", "position": 0},
        ).status_code == 409
        assert emp_client.patch(
            f"/api/tasks/{task_a.id}/move",
            json={"status": "Completed", "position": 0},
        ).status_code == 409
        assert admin_client.delete(f"/api/tasks/{task_a.id}").status_code == 409
        assert admin_client.post(f"/api/tasks/{task_a.id}/remind").status_code == 409

        # Restore project -> clears metadata and restores write access & active list.
        restored = admin_client.post(f"/api/projects/{proj_a.id}/restore")
        assert restored.status_code == 200
        assert restored.json()["is_archived"] is False
        assert restored.json()["archived_at"] is None
        assert restored.json()["archived_by"] is None
        assert restored.json()["archived_by_name"] is None

        assert [p["id"] for p in admin_client.get("/api/projects").json()] == [proj_a.id]
        assert admin_client.get("/api/projects?archived=true").json() == []
        assert admin_client.patch(f"/api/tasks/{task_a.id}", json={"title": "Editable again"}).status_code == 200
    finally:
        admin_client.close()
        emp_client.close()
        app.dependency_overrides.clear()


def test_archived_tasks_excluded_from_dashboards_progress_alerts_and_lists(
    db_session: Session,
) -> None:
    _ca, _cb, _admin_a, emp_a, _emp_b, proj_a, _proj_b, _task_a, _unassigned, _tb = _seed_two_companies(
        db_session
    )
    admin_client = _login_client(db_session, "arc_admin_a", "PassAlpha123")
    emp_client = _login_client(db_session, "arc_alice_a", "PassAlpha123")
    try:
        # Before archive: visible everywhere.
        assert admin_client.get("/api/dashboard").json()["total_tasks"] == 2
        assert emp_client.get("/api/dashboard/me").json()["total_tasks"] == 1
        assert len(admin_client.get("/api/tasks").json()) == 2
        assert admin_client.get("/api/employees").json()[0]["overdue_count"] == 1

        # Archive project -> excluded from dashboards, progress, alerts, and global task lists.
        assert admin_client.post(f"/api/projects/{proj_a.id}/archive").status_code == 200

        dash = admin_client.get("/api/dashboard").json()
        assert dash["total_projects"] == 0
        assert dash["total_tasks"] == 0
        assert dash["overdue_tasks"] == 0
        assert dash["status_counts"] == {"todo": 0, "in_progress": 0, "review": 0, "completed": 0}
        # Employee remains listed with 0 active tasks (outer join preserved).
        assert dash["tasks_per_employee"] == [
            {"employee_id": emp_a.id, "name": emp_a.name, "task_count": 0},
            {"employee_id": None, "name": "Unassigned", "task_count": 0},
        ]

        my_dash = emp_client.get("/api/dashboard/me").json()
        assert my_dash["total_tasks"] == 0
        assert my_dash["overdue_tasks"] == 0
        assert my_dash["tasks"] == []

        prog = admin_client.get("/api/progress").json()
        assert prog["status_counts"] == {"todo": 0, "in_progress": 0, "review": 0, "completed": 0}
        assert all(b["created"] == 0 and b["completed"] == 0 for b in prog["weekly"])
        assert all(p["total"] == 0 for p in prog["per_employee"])

        emp_rows = admin_client.get("/api/employees").json()
        assert emp_rows[0]["overdue_count"] == 0
        assert emp_rows[0]["due_soon_count"] == 0
        assert admin_client.post(
            f"/api/employees/{emp_a.id}/alert",
            json={"message": "Checking in"},
        ).status_code == 422

        assert admin_client.get("/api/tasks").json() == []
        assert emp_client.get("/api/tasks").json() == []

        # Restore -> everything reappears cleanly.
        assert admin_client.post(f"/api/projects/{proj_a.id}/restore").status_code == 200
        assert admin_client.get("/api/dashboard").json()["total_tasks"] == 2
        assert emp_client.get("/api/dashboard/me").json()["total_tasks"] == 1
        assert len(admin_client.get("/api/tasks").json()) == 2
        assert admin_client.get("/api/employees").json()[0]["overdue_count"] == 1
    finally:
        admin_client.close()
        emp_client.close()
        app.dependency_overrides.clear()


def test_archive_permissions_and_company_isolation(
    db_session: Session,
    admin_user: Employee,
) -> None:
    _ca, _cb, _admin_a, _emp_a, _emp_b, proj_a, proj_b, _ta, _un, _tb = _seed_two_companies(db_session)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        # Unauthenticated -> 401.
        with TestClient(app) as anon_client:
            assert anon_client.post(f"/api/projects/{proj_a.id}/archive").status_code == 401
            assert anon_client.post(f"/api/projects/{proj_a.id}/restore").status_code == 401

        # Employee -> 403.
        with TestClient(app) as emp_client:
            assert (
                emp_client.post(
                    "/api/auth/login",
                    json={"username": "arc_alice_a", "password": "PassAlpha123"},
                ).status_code
                == 200
            )
            assert emp_client.post(f"/api/projects/{proj_a.id}/archive").status_code == 403
            assert emp_client.post(f"/api/projects/{proj_a.id}/restore").status_code == 403

        # Company A admin cannot archive/restore Company B project -> 404.
        with TestClient(app) as admin_a_client:
            assert (
                admin_a_client.post(
                    "/api/auth/login",
                    json={"username": "arc_admin_a", "password": "PassAlpha123"},
                ).status_code
                == 200
            )
            assert admin_a_client.post(f"/api/projects/{proj_b.id}/archive").status_code == 404
            assert admin_a_client.post(f"/api/projects/{proj_b.id}/restore").status_code == 404

        # Super Admin can archive and restore any company's project.
        with TestClient(app) as super_client:
            assert (
                super_client.post(
                    "/api/auth/login",
                    json={"username": admin_user.username, "password": "AdminTestPassword123"},
                ).status_code
                == 200
            )
            assert super_client.post(f"/api/projects/{proj_b.id}/archive").status_code == 200
            assert super_client.post(f"/api/projects/{proj_b.id}/restore").status_code == 200
    finally:
        app.dependency_overrides.clear()
