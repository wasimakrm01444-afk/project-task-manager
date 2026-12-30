from collections.abc import Generator
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dates import get_today_ist
from app.core.security import hash_password
from app.main import app
from app.models import Company, Employee, Issue, IssueSeverity, Project, Task, TaskPriority, TaskStatus


def test_global_search_and_overdue_filter_respect_company_isolation(
    db_session: Session,
    admin_user: Employee,
) -> None:
    today = get_today_ist()
    comp_a = Company(name="Search Alpha")
    comp_b = Company(name="Search Beta")
    db_session.add_all([comp_a, comp_b])
    db_session.flush()

    emp_a = Employee(
        company_id=comp_a.id,
        name="Alice",
        username="srch_alice",
        email="srch_alice@example.com",
        role="Developer",
        password_hash=hash_password("PassAlpha123"),
    )
    emp_b = Employee(
        company_id=comp_b.id,
        name="Bob",
        username="srch_bob",
        email="srch_bob@example.com",
        role="Developer",
        password_hash=hash_password("PassBeta123"),
    )
    proj_a = Project(company_id=comp_a.id, name="Falcon Portal", description="Internal")
    proj_b = Project(company_id=comp_b.id, name="Falcon Secret", description="External")
    db_session.add_all([emp_a, emp_b, proj_a, proj_b])
    db_session.flush()

    t_overdue = Task(
        project_id=proj_a.id,
        assigned_to=emp_a.id,
        title="Falcon overdue task",
        description="",
        status=TaskStatus.IN_PROGRESS,
        priority=TaskPriority.HIGH,
        position=0,
        due_date=today - timedelta(days=2),
    )
    t_future = Task(
        project_id=proj_a.id,
        assigned_to=emp_a.id,
        title="Falcon future task",
        description="",
        status=TaskStatus.TODO,
        priority=TaskPriority.LOW,
        position=0,
        due_date=today + timedelta(days=5),
    )
    t_beta = Task(
        project_id=proj_b.id,
        assigned_to=emp_b.id,
        title="Falcon secret task",
        description="",
        status=TaskStatus.TODO,
        priority=TaskPriority.HIGH,
        position=0,
        due_date=today - timedelta(days=1),
    )
    issue_a = Issue(
        project_id=proj_a.id,
        reporter_id=emp_a.id,
        title="Falcon login issue",
        description="",
        severity=IssueSeverity.HIGH,
    )
    issue_b = Issue(
        project_id=proj_b.id,
        reporter_id=emp_b.id,
        title="Falcon beta issue",
        description="",
        severity=IssueSeverity.CRITICAL,
    )
    db_session.add_all([t_overdue, t_future, t_beta, issue_a, issue_b])
    db_session.commit()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as anon, TestClient(app) as alice_c, TestClient(app) as super_c:
            assert anon.get("/api/search?q=Falcon").status_code == 401
            assert alice_c.post("/api/auth/login", json={"username": "srch_alice", "password": "PassAlpha123"}).status_code == 200
            assert super_c.post("/api/auth/login", json={"username": admin_user.username, "password": "AdminTestPassword123"}).status_code == 200

            # Blank query returns empty groups.
            assert alice_c.get("/api/search?q=%20%20").json() == {
                "query": "",
                "projects": [],
                "tasks": [],
                "issues": [],
            }

            # Alice sees only Company A items.
            res_a = alice_c.get("/api/search?q=falcon").json()
            assert [p["name"] for p in res_a["projects"]] == ["Falcon Portal"]
            assert {t["title"] for t in res_a["tasks"]} == {"Falcon overdue task", "Falcon future task"}
            assert [i["title"] for i in res_a["issues"]] == ["Falcon login issue"]

            # Super Admin sees both companies.
            res_s = super_c.get("/api/search?q=falcon").json()
            assert len(res_s["projects"]) == 2
            assert len(res_s["tasks"]) == 3
            assert len(res_s["issues"]) == 2

            # overdue=true filter works and stays company-isolated.
            od_a = alice_c.get("/api/tasks?overdue=true").json()
            assert [t["title"] for t in od_a] == ["Falcon overdue task"]
            od_s = super_c.get("/api/tasks?overdue=true").json()
            assert {t["title"] for t in od_s} == {"Falcon overdue task", "Falcon secret task"}
    finally:
        app.dependency_overrides.clear()
