from collections.abc import Generator
from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.database import get_db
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


def _seed_bench_scenario(db_session: Session):
    comp_a = Company(name="Bench Alpha")
    comp_b = Company(name="Bench Beta")
    db_session.add_all([comp_a, comp_b])
    db_session.flush()

    admin_a = Employee(
        company_id=comp_a.id,
        name="Alpha Admin",
        username="bench_admin_a",
        email="admin_a@bench.example.com",
        role="Manager",
        is_admin=True,
        is_super_admin=False,
        password_hash=hash_password("AdminPass123"),
    )
    emp_a = Employee(
        company_id=comp_a.id,
        name="Alpha Dev",
        username="bench_emp_a",
        email="emp_a@bench.example.com",
        role="QA Engineer",
        is_admin=False,
        is_super_admin=False,
        password_hash=hash_password("EmpPass12345"),
    )
    bench_qa_b = Employee(
        company_id=comp_b.id,
        name="Beta Bench QA",
        username="beta_bench_qa",
        email="qa_b@bench.example.com",
        role="Senior QA Engineer",
        is_admin=False,
        is_super_admin=False,
        password_hash=hash_password("EmpPass12345"),
    )
    completed_only_b = Employee(
        company_id=comp_b.id,
        name="Beta Done Dev",
        username="beta_done_dev",
        email="done_b@bench.example.com",
        role="Backend Developer",
        is_admin=False,
        is_super_admin=False,
        password_hash=hash_password("EmpPass12345"),
    )
    archived_only_b = Employee(
        company_id=comp_b.id,
        name="Beta Archived Dev",
        username="beta_arch_dev",
        email="arch_b@bench.example.com",
        role="Backend Developer",
        is_admin=False,
        is_super_admin=False,
        password_hash=hash_password("EmpPass12345"),
    )
    busy_b = Employee(
        company_id=comp_b.id,
        name="Beta Busy QA",
        username="beta_busy_qa",
        email="busy_b@bench.example.com",
        role="QA Engineer",
        is_admin=False,
        is_super_admin=False,
        password_hash=hash_password("EmpPass12345"),
    )
    admin_b = Employee(
        company_id=comp_b.id,
        name="Beta Admin",
        username="bench_admin_b",
        email="admin_b@bench.example.com",
        role="QA Manager",
        is_admin=True,
        is_super_admin=False,
        password_hash=hash_password("AdminPass123"),
    )
    proj_a = Project(company_id=comp_a.id, name="Alpha Delivery", description="A")
    proj_b = Project(company_id=comp_b.id, name="Beta Core", description="B")
    proj_b_arch = Project(
        company_id=comp_b.id,
        name="Beta Archived",
        description="Old",
        archived_at=datetime.now(timezone.utc),
    )
    db_session.add_all(
        [
            admin_a,
            emp_a,
            bench_qa_b,
            completed_only_b,
            archived_only_b,
            busy_b,
            admin_b,
            proj_a,
            proj_b,
            proj_b_arch,
        ]
    )
    db_session.flush()

    db_session.add_all(
        [
            Task(
                project_id=proj_b.id,
                assigned_to=busy_b.id,
                title="Active Beta QA task",
                description="",
                status=TaskStatus.IN_PROGRESS,
                priority=TaskPriority.HIGH,
            ),
            Task(
                project_id=proj_b.id,
                assigned_to=completed_only_b.id,
                title="Done Beta task",
                description="",
                status=TaskStatus.COMPLETED,
                priority=TaskPriority.LOW,
            ),
            Task(
                project_id=proj_b_arch.id,
                assigned_to=archived_only_b.id,
                title="Archived Beta task",
                description="",
                status=TaskStatus.TODO,
                priority=TaskPriority.MEDIUM,
            ),
        ]
    )
    db_session.commit()
    return (
        comp_a,
        comp_b,
        admin_a,
        emp_a,
        bench_qa_b,
        completed_only_b,
        archived_only_b,
        busy_b,
        admin_b,
        proj_a,
        proj_b,
    )


def test_cross_company_bench_candidates_and_member_assignment(db_session: Session) -> None:
    (
        _comp_a,
        _comp_b,
        admin_a,
        emp_a,
        bench_qa_b,
        completed_only_b,
        archived_only_b,
        busy_b,
        _admin_b,
        proj_a,
        proj_b,
    ) = _seed_bench_scenario(db_session)

    emp_client = _login_client(db_session, emp_a.username, "EmpPass12345")
    admin_client = _login_client(db_session, admin_a.username, "AdminPass123")
    try:
        # Regular employee cannot browse bench candidates -> 403.
        assert emp_client.get(f"/api/projects/{proj_a.id}/bench-candidates").status_code == 403

        # Foreign project returns 404.
        assert admin_client.get(f"/api/projects/{proj_b.id}/bench-candidates").status_code == 404

        # All bench candidates from other companies: includes 0-open-task, completed-only,
        # and archived-only; excludes busy, same-company, and admin.
        all_resp = admin_client.get(f"/api/projects/{proj_a.id}/bench-candidates")
        assert all_resp.status_code == 200
        all_data = all_resp.json()
        assert {item["employee_id"] for item in all_data} == {
            bench_qa_b.id,
            completed_only_b.id,
            archived_only_b.id,
        }
        # Ensure sensitive fields are never exposed.
        for item in all_data:
            assert set(item.keys()) == {
                "employee_id",
                "name",
                "role",
                "company_id",
                "company_name",
            }

        # Filter by qualification/role ("qa").
        qa_resp = admin_client.get(
            f"/api/projects/{proj_a.id}/bench-candidates",
            params={"qualification": "qa"},
        )
        assert qa_resp.status_code == 200
        assert [item["employee_id"] for item in qa_resp.json()] == [bench_qa_b.id]

        # Busy cross-company employee CANNOT be added to project members -> 422.
        assert admin_client.post(
            f"/api/projects/{proj_a.id}/members",
            json={"employee_id": busy_b.id},
        ).status_code == 422

        # Cross-company employee who is NOT yet a project member CANNOT be assigned a task -> 422.
        assert admin_client.post(
            "/api/tasks",
            json={
                "project_id": proj_a.id,
                "title": "Premature task",
                "assigned_to": bench_qa_b.id,
            },
        ).status_code == 422

        # Benched cross-company employee CAN be added to project members -> 201 with is_external=True.
        add_resp = admin_client.post(
            f"/api/projects/{proj_a.id}/members",
            json={"employee_id": bench_qa_b.id},
        )
        assert add_resp.status_code == 201
        member = add_resp.json()
        assert member["is_external"] is True
        assert member["company_name"] == "Bench Beta"

        # Once added, they no longer appear in bench-candidates for this project.
        after_add = admin_client.get(
            f"/api/projects/{proj_a.id}/bench-candidates",
            params={"qualification": "qa"},
        )
        assert after_add.status_code == 200
        assert after_add.json() == []

        # Now Alpha Admin CAN assign a task and an issue in Alpha Delivery to the external member.
        task_resp = admin_client.post(
            "/api/tasks",
            json={
                "project_id": proj_a.id,
                "title": "QA regression suite",
                "assigned_to": bench_qa_b.id,
            },
        )
        assert task_resp.status_code == 201
        assert task_resp.json()["assigned_to"] == bench_qa_b.id

        issue_resp = admin_client.post(
            f"/api/projects/{proj_a.id}/issues",
            json={"title": "Check login bug", "description": "Edge case"},
        )
        assert issue_resp.status_code == 201
        assign_issue = admin_client.patch(
            f"/api/issues/{issue_resp.json()['id']}",
            json={"assigned_to": bench_qa_b.id},
        )
        assert assign_issue.status_code == 200
        assert assign_issue.json()["assigned_to"] == bench_qa_b.id
    finally:
        emp_client.close()
        admin_client.close()
        app.dependency_overrides.clear()
