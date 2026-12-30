from collections.abc import Generator
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dates import get_today_ist
from app.core.security import hash_password
from app.main import app
from app.models import Company, Employee, Project, Task, TaskPriority, TaskStatus
from create_admin import create_admin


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
    comp_a = Company(name="Company Alpha")
    comp_b = Company(name="Company Beta")
    db_session.add_all([comp_a, comp_b])
    db_session.flush()

    admin_a = Employee(
        company_id=comp_a.id,
        name="Admin Alpha",
        username="admin_a",
        email="admin_a@alpha.example.com",
        role="Company Administrator",
        is_admin=True,
        is_super_admin=False,
        password_hash=hash_password("PasswordA123"),
    )
    emp_a = Employee(
        company_id=comp_a.id,
        name="Alice Alpha",
        username="alice_a",
        email="alice@alpha.example.com",
        role="Developer",
        is_admin=False,
        is_super_admin=False,
        password_hash=hash_password("PasswordA123"),
    )
    admin_b = Employee(
        company_id=comp_b.id,
        name="Admin Beta",
        username="admin_b",
        email="admin_b@beta.example.com",
        role="Company Administrator",
        is_admin=True,
        is_super_admin=False,
        password_hash=hash_password("PasswordB123"),
    )
    emp_b = Employee(
        company_id=comp_b.id,
        name="Bob Beta",
        username="bob_b",
        email="bob@beta.example.com",
        role="Developer",
        is_admin=False,
        is_super_admin=False,
        password_hash=hash_password("PasswordB123"),
    )
    proj_a = Project(company_id=comp_a.id, name="Alpha Project", description="A only")
    proj_b = Project(company_id=comp_b.id, name="Beta Project", description="B only")
    db_session.add_all([admin_a, emp_a, admin_b, emp_b, proj_a, proj_b])
    db_session.flush()

    task_a = Task(
        project_id=proj_a.id,
        assigned_to=emp_a.id,
        title="Alpha task",
        description="",
        status=TaskStatus.TODO,
        priority=TaskPriority.MEDIUM,
        due_date=today - timedelta(days=1),
    )
    task_b = Task(
        project_id=proj_b.id,
        assigned_to=emp_b.id,
        title="Beta task",
        description="",
        status=TaskStatus.IN_PROGRESS,
        priority=TaskPriority.HIGH,
        due_date=today - timedelta(days=2),
    )
    db_session.add_all([task_a, task_b])
    db_session.commit()
    return comp_a, comp_b, admin_a, emp_a, admin_b, emp_b, proj_a, proj_b, task_a, task_b


def test_company_crud_is_super_admin_only(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    _comp_a, comp_b, admin_a, _emp_a, _admin_b, _emp_b, _proj_a, _proj_b, _ta, _tb = _seed_two_companies(db_session)

    # Super Admin creates and renames a company; duplicate returns 409.
    created = auth_client.post("/api/companies", json={"name": "  Gamma Corp  "})
    assert created.status_code == 201
    gamma_id = created.json()["id"]
    assert created.json()["name"] == "Gamma Corp"
    assert auth_client.post("/api/companies", json={"name": "gamma corp"}).status_code == 409

    renamed = auth_client.patch(f"/api/companies/{gamma_id}", json={"name": "Gamma Labs"})
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Gamma Labs"

    all_names = [c["name"] for c in auth_client.get("/api/companies").json()]
    assert "Company Alpha" in all_names
    assert "Company Beta" in all_names
    assert "Gamma Labs" in all_names

    # Company Admin sees only their own company and gets 403 on write operations.
    client_a = _login_client(db_session, "admin_a", "PasswordA123")
    try:
        rows = client_a.get("/api/companies").json()
        assert len(rows) == 1
        assert rows[0]["name"] == "Company Alpha"
        assert client_a.post("/api/companies", json={"name": "Rogue"}).status_code == 403
        assert client_a.patch(f"/api/companies/{comp_b.id}", json={"name": "Hacked"}).status_code == 403
    finally:
        client_a.close()


def test_company_a_cannot_read_or_modify_company_b_data(db_session: Session) -> None:
    comp_a, comp_b, _admin_a, emp_a, _admin_b, emp_b, proj_a, proj_b, task_a, task_b = _seed_two_companies(db_session)

    client_a = _login_client(db_session, "admin_a", "PasswordA123")
    try:
        # List endpoints return only Company A rows.
        assert [p["id"] for p in client_a.get("/api/projects").json()] == [proj_a.id]
        assert [t["id"] for t in client_a.get("/api/tasks").json()] == [task_a.id]
        assert [e["id"] for e in client_a.get("/api/employees").json()] == [emp_a.id]

        # Direct access by ID to Company B records returns 404 (hides existence).
        assert client_a.get(f"/api/projects/{proj_b.id}").status_code == 404
        assert client_a.patch(f"/api/projects/{proj_b.id}", json={"name": "Hacked"}).status_code == 404
        assert client_a.delete(f"/api/projects/{proj_b.id}").status_code == 404
        assert client_a.get(f"/api/projects/{proj_b.id}/tasks").status_code == 404

        assert client_a.get(f"/api/tasks/{task_b.id}").status_code == 404
        assert client_a.patch(f"/api/tasks/{task_b.id}", json={"status": "Completed"}).status_code == 404
        assert client_a.delete(f"/api/tasks/{task_b.id}").status_code == 404
        assert client_a.post(f"/api/tasks/{task_b.id}/remind").status_code == 404

        assert client_a.get(f"/api/employees/{emp_b.id}").status_code == 404
        assert client_a.post(f"/api/employees/{emp_b.id}/alert", json={"message": "Hi"}).status_code == 404
        assert client_a.post(f"/api/employees/{emp_b.id}/reset-password").status_code == 404

        # Passing Company B company_id as a query or body param returns 403.
        for path in (
            f"/api/projects?company_id={comp_b.id}",
            f"/api/tasks?company_id={comp_b.id}",
            f"/api/employees?company_id={comp_b.id}",
            f"/api/dashboard?company_id={comp_b.id}",
            f"/api/progress?company_id={comp_b.id}",
        ):
            assert client_a.get(path).status_code == 403, f"Expected 403 for {path}"

        assert client_a.post(
            "/api/projects",
            json={"name": "Cross", "description": "Nope", "company_id": comp_b.id},
        ).status_code == 403
        assert client_a.post(
            "/api/employees",
            json={
                "name": "Cross Emp",
                "username": "crossemp",
                "email": "cross@example.com",
                "role": "Dev",
                "password": "Password123",
                "company_id": comp_b.id,
            },
        ).status_code == 403

        # Cannot assign a Company A task to a Company B employee (422).
        assert client_a.post(
            "/api/tasks",
            json={"project_id": proj_a.id, "assigned_to": emp_b.id, "title": "Cross task"},
        ).status_code == 422
        assert client_a.patch(
            f"/api/tasks/{task_a.id}",
            json={"assigned_to": emp_b.id},
        ).status_code == 422

        # Dashboard and Progress count only Company A records.
        dash = client_a.get("/api/dashboard").json()
        assert dash["total_projects"] == 1
        assert dash["total_tasks"] == 1
        assert [row["employee_id"] for row in dash["tasks_per_employee"]] == [emp_a.id, None]

        prog = client_a.get("/api/progress").json()
        assert prog["status_counts"] == {"todo": 1, "in_progress": 0, "review": 0, "completed": 0}
        assert [row["employee_id"] for row in prog["per_employee"]] == [emp_a.id, None]
    finally:
        client_a.close()
        app.dependency_overrides.clear()


def test_employee_a_is_isolated_and_super_admin_sees_both(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    comp_a, comp_b, _admin_a, emp_a, _admin_b, _emp_b, proj_a, proj_b, task_a, task_b = _seed_two_companies(db_session)

    # Super Admin sees both and can filter by company_id.
    assert auth_client.get("/api/dashboard").json()["total_projects"] == 2
    assert auth_client.get(f"/api/dashboard?company_id={comp_a.id}").json()["total_tasks"] == 1
    assert auth_client.get(f"/api/projects?company_id={comp_b.id}").json()[0]["id"] == proj_b.id

    # Regular employee in Company A is isolated too.
    emp_client = _login_client(db_session, "alice_a", "PasswordA123")
    try:
        assert [p["id"] for p in emp_client.get("/api/projects").json()] == [proj_a.id]
        assert emp_client.get(f"/api/projects/{proj_b.id}").status_code == 404
        assert emp_client.get(f"/api/tasks/{task_b.id}").status_code == 404
        assert emp_client.patch(f"/api/tasks/{task_b.id}", json={"status": "Completed"}).status_code == 404
        rows = emp_client.get("/api/employees").json()
        assert [r["id"] for r in rows] == [emp_a.id]
        assert set(rows[0].keys()) == {"id", "name", "role"}
        assert emp_client.get(f"/api/projects?company_id={comp_b.id}").status_code == 403
        assert emp_client.get(f"/api/tasks/{task_a.id}").status_code == 200
    finally:
        emp_client.close()


def test_create_admin_cli_supports_super_and_company_admins(db_session: Session) -> None:
    super_admin, created_super = create_admin(db=db_session)
    assert created_super is True
    assert super_admin.is_admin is True
    assert super_admin.is_super_admin is True

    comp_admin, created_comp = create_admin(
        db=db_session,
        company_name="Beta Org",
        username="beta_admin",
        name="Beta Admin",
        email="beta_admin@example.com",
    )
    assert created_comp is True
    assert comp_admin.is_admin is True
    assert comp_admin.is_super_admin is False

    # Safe to run twice.
    same, created_again = create_admin(
        db=db_session,
        company_name="Beta Org",
        username="beta_admin",
        name="Beta Admin",
        email="beta_admin@example.com",
    )
    assert created_again is False
    assert same.id == comp_admin.id
