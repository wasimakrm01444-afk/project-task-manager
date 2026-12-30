from collections.abc import Generator
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dates import get_today_ist
from app.core.security import hash_password
from app.main import app
from app.models import Company, Employee, Project, Task, TaskPriority, TaskStatus
from app.services.project_service import compute_project_health


def test_project_health_boundary_rules() -> None:
    assert compute_project_health(open_tasks=0, overdue_tasks=0) == "On track"
    assert compute_project_health(open_tasks=4, overdue_tasks=0) == "On track"
    # Exactly 25% overdue is NOT > 25%, so At risk.
    assert compute_project_health(open_tasks=4, overdue_tasks=1) == "At risk"
    # Over 25% overdue -> Delayed.
    assert compute_project_health(open_tasks=4, overdue_tasks=2) == "Delayed"
    assert compute_project_health(open_tasks=5, overdue_tasks=1) == "At risk"
    assert compute_project_health(open_tasks=5, overdue_tasks=2) == "Delayed"


def test_project_health_workload_and_calendar_views(
    db_session: Session,
    admin_user: Employee,
) -> None:
    today = get_today_ist()
    month_str = f"{today.year:04d}-{today.month:02d}"

    comp_a = Company(name="Views Alpha")
    comp_b = Company(name="Views Beta")
    db_session.add_all([comp_a, comp_b])
    db_session.flush()

    admin_a = Employee(
        company_id=comp_a.id,
        name="Admin A",
        username="vw_admin_a",
        email="vw_admin_a@example.com",
        role="Admin",
        is_admin=True,
        password_hash=hash_password("PassAlpha123"),
    )
    alice = Employee(
        company_id=comp_a.id,
        name="Alice A",
        username="vw_alice",
        email="vw_alice@example.com",
        role="Developer",
        password_hash=hash_password("PassAlpha123"),
    )
    bob = Employee(
        company_id=comp_a.id,
        name="Bob A",
        username="vw_bob",
        email="vw_bob@example.com",
        role="QA",
        password_hash=hash_password("PassAlpha123"),
    )
    carol_b = Employee(
        company_id=comp_b.id,
        name="Carol B",
        username="vw_carol",
        email="vw_carol@example.com",
        role="Developer",
        password_hash=hash_password("PassBeta123"),
    )
    proj_a = Project(company_id=comp_a.id, name="Alpha Health", description="A")
    proj_b = Project(company_id=comp_b.id, name="Beta Health", description="B")
    db_session.add_all([admin_a, alice, bob, carol_b, proj_a, proj_b])
    db_session.flush()

    # 3 open tasks: 1 overdue (33% > 25% -> Delayed), 1 completed past due (excluded from open/overdue).
    t_overdue = Task(
        project_id=proj_a.id,
        assigned_to=alice.id,
        title="Overdue Alice",
        description="",
        status=TaskStatus.IN_PROGRESS,
        priority=TaskPriority.HIGH,
        position=0,
        due_date=today - timedelta(days=1),
    )
    t_bob = Task(
        project_id=proj_a.id,
        assigned_to=bob.id,
        title="Due today Bob",
        description="",
        status=TaskStatus.TODO,
        priority=TaskPriority.MEDIUM,
        position=0,
        due_date=today,
    )
    t_unassigned = Task(
        project_id=proj_a.id,
        assigned_to=None,
        title="Unassigned open",
        description="",
        status=TaskStatus.REVIEW,
        priority=TaskPriority.LOW,
        position=0,
        due_date=today,
    )
    t_done = Task(
        project_id=proj_a.id,
        assigned_to=alice.id,
        title="Completed task",
        description="",
        status=TaskStatus.COMPLETED,
        priority=TaskPriority.LOW,
        position=0,
        due_date=today - timedelta(days=2),
    )
    t_beta = Task(
        project_id=proj_b.id,
        assigned_to=carol_b.id,
        title="Beta due today",
        description="",
        status=TaskStatus.TODO,
        priority=TaskPriority.HIGH,
        position=0,
        due_date=today,
    )
    db_session.add_all([t_overdue, t_bob, t_unassigned, t_done, t_beta])
    db_session.commit()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with (
            TestClient(app) as anon,
            TestClient(app) as admin_a_c,
            TestClient(app) as alice_c,
            TestClient(app) as bob_c,
            TestClient(app) as super_c,
        ):
            assert anon.get("/api/workload").status_code == 401
            assert anon.get("/api/calendar").status_code == 401

            assert admin_a_c.post("/api/auth/login", json={"username": "vw_admin_a", "password": "PassAlpha123"}).status_code == 200
            assert alice_c.post("/api/auth/login", json={"username": "vw_alice", "password": "PassAlpha123"}).status_code == 200
            assert bob_c.post("/api/auth/login", json={"username": "vw_bob", "password": "PassAlpha123"}).status_code == 200
            assert super_c.post("/api/auth/login", json={"username": admin_user.username, "password": "AdminTestPassword123"}).status_code == 200

            # Project health API check.
            proj_data = admin_a_c.get(f"/api/projects/{proj_a.id}").json()
            assert proj_data["total_tasks"] == 4
            assert proj_data["completed_tasks"] == 1
            assert proj_data["open_tasks"] == 3
            assert proj_data["overdue_tasks"] == 1
            assert proj_data["progress_percent"] == 25
            assert proj_data["health"] == "Delayed"

            # Workload is admin-only (403 for employee) and company-isolated.
            assert alice_c.get("/api/workload").status_code == 403
            assert admin_a_c.get(f"/api/workload?company_id={comp_b.id}").status_code == 403

            wl = admin_a_c.get("/api/workload").json()
            by_name = {lane["name"]: lane for lane in wl["lanes"]}
            assert "Carol B" not in by_name
            assert [t["title"] for t in by_name["Alice A"]["tasks"]] == ["Overdue Alice"]
            assert [t["title"] for t in by_name["Bob A"]["tasks"]] == ["Due today Bob"]
            assert [t["title"] for t in by_name["Unassigned"]["tasks"]] == ["Unassigned open"]

            # Reassigning via PATCH sends notification to Bob.
            assert admin_a_c.patch(f"/api/tasks/{t_unassigned.id}", json={"assigned_to": bob.id}).status_code == 200
            assert bob_c.get("/api/notifications/unread-count").json()["unread_count"] == 1

            # Calendar: employees see ONLY own tasks; Company A admin sees Company A only; invalid month -> 422.
            assert admin_a_c.get("/api/calendar?month=2026-13").status_code == 422
            assert admin_a_c.get(f"/api/calendar?month={month_str}&company_id={comp_b.id}").status_code == 403

            cal_alice = alice_c.get(f"/api/calendar?month={month_str}").json()
            assert {t["title"] for t in cal_alice["tasks"]} == {"Overdue Alice", "Completed task"}

            cal_admin = admin_a_c.get(f"/api/calendar?month={month_str}").json()
            assert "Beta due today" not in {t["title"] for t in cal_admin["tasks"]}

            cal_super = super_c.get(f"/api/calendar?month={month_str}").json()
            assert "Beta due today" in {t["title"] for t in cal_super["tasks"]}
    finally:
        app.dependency_overrides.clear()
