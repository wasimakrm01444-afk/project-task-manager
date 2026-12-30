from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import hash_password
from app.main import app
from app.models import Company, Employee, Project, ProjectMember, Task, TaskPriority, TaskStatus


def _login_client(db_session: Session, username: str, password: str) -> TestClient:
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    return client


def _seed_issue_world(db_session: Session):
    comp_a = Company(name="Issue Alpha")
    comp_b = Company(name="Issue Beta")
    db_session.add_all([comp_a, comp_b])
    db_session.flush()

    admin_a = Employee(
        company_id=comp_a.id,
        name="Admin A",
        username="iss_admin_a",
        email="iss_admin_a@example.com",
        role="Admin",
        is_admin=True,
        password_hash=hash_password("PassAlpha123"),
    )
    alice = Employee(
        company_id=comp_a.id,
        name="Alice Reporter",
        username="iss_alice",
        email="iss_alice@example.com",
        role="QA",
        is_admin=False,
        password_hash=hash_password("PassAlpha123"),
    )
    bob = Employee(
        company_id=comp_a.id,
        name="Bob Assignee",
        username="iss_bob",
        email="iss_bob@example.com",
        role="Developer",
        is_admin=False,
        password_hash=hash_password("PassAlpha123"),
    )
    outsider = Employee(
        company_id=comp_a.id,
        name="Eve Outsider",
        username="iss_eve",
        email="iss_eve@example.com",
        role="DevOps",
        is_admin=False,
        password_hash=hash_password("PassAlpha123"),
    )
    admin_b = Employee(
        company_id=comp_b.id,
        name="Admin B",
        username="iss_admin_b",
        email="iss_admin_b@example.com",
        role="Admin",
        is_admin=True,
        password_hash=hash_password("PassBeta123"),
    )
    carol_b = Employee(
        company_id=comp_b.id,
        name="Carol Beta",
        username="iss_carol",
        email="iss_carol@example.com",
        role="Developer",
        is_admin=False,
        password_hash=hash_password("PassBeta123"),
    )
    proj_a = Project(company_id=comp_a.id, name="Alpha Issues", description="A")
    proj_b = Project(company_id=comp_b.id, name="Beta Issues", description="B")
    db_session.add_all([admin_a, alice, bob, outsider, admin_b, carol_b, proj_a, proj_b])
    db_session.flush()

    db_session.add_all(
        [
            ProjectMember(project_id=proj_a.id, employee_id=alice.id),
            ProjectMember(project_id=proj_a.id, employee_id=bob.id),
        ]
    )
    task_a = Task(
        project_id=proj_a.id,
        assigned_to=bob.id,
        title="Login bug task",
        description="",
        status=TaskStatus.IN_PROGRESS,
        priority=TaskPriority.HIGH,
        position=0,
    )
    db_session.add(task_a)
    db_session.commit()
    return admin_a, alice, bob, outsider, admin_b, carol_b, proj_a, proj_b, task_a


def test_issue_lifecycle_permissions_mentions_and_notifications(db_session: Session) -> None:
    _admin_a, alice, bob, eve, _admin_b, _carol_b, proj_a, proj_b, task_a = _seed_issue_world(
        db_session
    )
    admin_client = _login_client(db_session, "iss_admin_a", "PassAlpha123")
    alice_client = _login_client(db_session, "iss_alice", "PassAlpha123")
    bob_client = _login_client(db_session, "iss_bob", "PassAlpha123")
    eve_client = _login_client(db_session, "iss_eve", "PassAlpha123")
    admin_b_client = _login_client(db_session, "iss_admin_b", "PassBeta123")
    carol_b_client = _login_client(db_session, "iss_carol", "PassBeta123")
    try:
        # Non-member Eve cannot raise issue (403); Company B admin cannot raise on A (404).
        assert eve_client.post(
            f"/api/projects/{proj_a.id}/issues",
            json={"title": "Blocked", "severity": "Low"},
        ).status_code == 403
        assert admin_b_client.post(
            f"/api/projects/{proj_a.id}/issues",
            json={"title": "Cross", "severity": "Low"},
        ).status_code == 404

        # Member Alice raises Critical issue linked to task_a -> notifies Admin A & Bob, not Alice.
        created = alice_client.post(
            f"/api/projects/{proj_a.id}/issues",
            json={
                "title": "500 on login",
                "description": "Happens with blank username.",
                "severity": "Critical",
                "task_id": task_a.id,
            },
        )
        assert created.status_code == 201
        issue = created.json()
        issue_id = issue["id"]
        assert issue["reporter_id"] == alice.id
        assert issue["status"] == "Open"
        assert issue["task_id"] == task_a.id
        assert [a["action"] for a in issue["activities"]] == ["CREATED"]

        assert alice_client.get("/api/notifications/unread-count").json() == {"unread_count": 0}
        assert admin_client.get("/api/notifications/unread-count").json() == {"unread_count": 1}
        assert bob_client.get("/api/notifications/unread-count").json() == {"unread_count": 1}
        assert admin_b_client.get("/api/notifications/unread-count").json() == {"unread_count": 0}

        # Clear Bob/Admin notifications before assign test.
        admin_client.post("/api/notifications/read-all")
        bob_client.post("/api/notifications/read-all")

        # Non-admin cannot assign (403); Admin A assigns to Bob -> notifies Bob.
        assert alice_client.patch(
            f"/api/issues/{issue_id}",
            json={"assigned_to": bob.id},
        ).status_code == 403
        assert admin_client.patch(
            f"/api/issues/{issue_id}",
            json={"assigned_to": bob.id},
        ).status_code == 200
        bob_notifs = bob_client.get("/api/notifications?unread_only=true").json()
        assert bob_notifs["items"][0]["type"] == "ISSUE_ASSIGNED"
        bob_client.post("/api/notifications/read-all")

        # Alice (reporter, not assignee) cannot change status to In Progress (403).
        assert alice_client.patch(
            f"/api/issues/{issue_id}",
            json={"status": "In Progress"},
        ).status_code == 403

        # Assignee Bob moves Open -> In Progress -> Resolved (sets resolved_at, notifies Alice & Admin).
        assert bob_client.patch(f"/api/issues/{issue_id}", json={"status": "In Progress"}).status_code == 200
        resolved = bob_client.patch(f"/api/issues/{issue_id}", json={"status": "Resolved"})
        assert resolved.status_code == 200
        assert resolved.json()["resolved_at"] is not None
        assert alice_client.get("/api/notifications/unread-count").json()["unread_count"] >= 1
        assert admin_client.get("/api/notifications/unread-count").json()["unread_count"] >= 1

        # Assignee Bob (not reporter or admin) CANNOT reopen (403 via both /reopen and PATCH).
        assert bob_client.post(f"/api/issues/{issue_id}/reopen").status_code == 403
        assert bob_client.patch(f"/api/issues/{issue_id}", json={"status": "Open"}).status_code == 403

        # Reporter Alice CAN reopen -> clears resolved_at and logs REOPENED.
        reopened = alice_client.post(f"/api/issues/{issue_id}/reopen")
        assert reopened.status_code == 200
        assert reopened.json()["status"] == "Open"
        assert reopened.json()["resolved_at"] is None
        assert any(a["action"] == "REOPENED" for a in reopened.json()["activities"])

        # Reopening an already Open issue -> 409.
        assert alice_client.post(f"/api/issues/{issue_id}/reopen").status_code == 409

        # Comment with @username mention (same-company @iss_bob notified, cross-company @iss_carol ignored).
        bob_client.post("/api/notifications/read-all")
        carol_b_client.post("/api/notifications/read-all")
        comm = alice_client.post(
            f"/api/issues/{issue_id}/comments",
            json={"body": "Please double check @iss_bob and @iss_carol and @iss_alice"},
        )
        assert comm.status_code == 201
        assert len(comm.json()["comments"]) == 1
        assert any(a["action"] == "COMMENTED" for a in comm.json()["activities"])
        bob_mentions = bob_client.get("/api/notifications?unread_only=true").json()
        assert any(n["type"] == "COMMENT_MENTION" for n in bob_mentions["items"])
        assert carol_b_client.get("/api/notifications/unread-count").json() == {"unread_count": 0}

        # Non-member Eve cannot comment (403); Company B admin cannot read or update (404).
        assert eve_client.post(f"/api/issues/{issue_id}/comments", json={"body": "Hi"}).status_code == 403
        assert admin_b_client.get(f"/api/issues/{issue_id}").status_code == 404
        assert admin_b_client.patch(f"/api/issues/{issue_id}", json={"status": "Closed"}).status_code == 404
        assert admin_b_client.get(f"/api/projects/{proj_b.id}/issues").status_code == 200

        # Filters work.
        assert len(admin_client.get(f"/api/projects/{proj_a.id}/issues?severity=Critical").json()) == 1
        assert admin_client.get(f"/api/projects/{proj_a.id}/issues?severity=Low").json() == []

        # Archive project -> all issue writes return 409; read still works.
        assert admin_client.post(f"/api/projects/{proj_a.id}/archive").status_code == 200
        assert alice_client.post(
            f"/api/projects/{proj_a.id}/issues",
            json={"title": "Blocked on archive"},
        ).status_code == 409
        assert admin_client.patch(f"/api/issues/{issue_id}", json={"status": "Closed"}).status_code == 409
        assert alice_client.post(f"/api/issues/{issue_id}/comments", json={"body": "Blocked"}).status_code == 409
        assert admin_client.get(f"/api/issues/{issue_id}").status_code == 200
    finally:
        admin_client.close()
        alice_client.close()
        bob_client.close()
        eve_client.close()
        admin_b_client.close()
        carol_b_client.close()
        app.dependency_overrides.clear()


def test_issue_edge_permissions_validation_and_super_admin_isolation(
    db_session: Session,
    admin_user: Employee,
) -> None:
    admin_a, alice, bob, eve, _admin_b, carol_b, proj_a, proj_b, _task_a = _seed_issue_world(
        db_session
    )
    task_b = Task(
        project_id=proj_b.id,
        assigned_to=carol_b.id,
        title="Beta task",
        description="",
        status=TaskStatus.TODO,
        priority=TaskPriority.LOW,
        position=0,
    )
    db_session.add(task_b)
    db_session.commit()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as anon:
            assert anon.get(f"/api/projects/{proj_a.id}/issues").status_code == 401
            assert anon.post(
                f"/api/projects/{proj_a.id}/issues",
                json={"title": "No auth"},
            ).status_code == 401

        with (
            TestClient(app) as admin_a_c,
            TestClient(app) as alice_c,
            TestClient(app) as eve_c,
            TestClient(app) as carol_b_c,
            TestClient(app) as super_c,
        ):
            assert admin_a_c.post("/api/auth/login", json={"username": "iss_admin_a", "password": "PassAlpha123"}).status_code == 200
            assert alice_c.post("/api/auth/login", json={"username": "iss_alice", "password": "PassAlpha123"}).status_code == 200
            assert eve_c.post("/api/auth/login", json={"username": "iss_eve", "password": "PassAlpha123"}).status_code == 200
            assert carol_b_c.post("/api/auth/login", json={"username": "iss_carol", "password": "PassBeta123"}).status_code == 200
            assert super_c.post("/api/auth/login", json={"username": admin_user.username, "password": "AdminTestPassword123"}).status_code == 200

            # Validation errors: blank title, invalid severity, task from wrong project.
            assert alice_c.post(f"/api/projects/{proj_a.id}/issues", json={"title": "   "}).status_code == 422
            assert alice_c.post(
                f"/api/projects/{proj_a.id}/issues",
                json={"title": "Bad sev", "severity": "Blocker"},
            ).status_code == 422
            assert alice_c.post(
                f"/api/projects/{proj_a.id}/issues",
                json={"title": "Cross task", "task_id": task_b.id},
            ).status_code == 404

            # Create issue as Alice.
            issue = alice_c.post(
                f"/api/projects/{proj_a.id}/issues",
                json={"title": "Validation edge", "severity": "High"},
            ).json()
            issue_id = issue["id"]

            # Non-admin cannot change title/description/severity or unassigned status (403).
            for payload in (
                {"title": "Nope"},
                {"description": "Nope"},
                {"severity": "Low"},
                {"status": "In Progress"},
            ):
                assert alice_c.patch(f"/api/issues/{issue_id}", json=payload).status_code == 403

            # Admin cannot assign to Company B employee or to an admin account (422).
            assert admin_a_c.patch(f"/api/issues/{issue_id}", json={"assigned_to": carol_b.id}).status_code == 422
            assert admin_a_c.patch(f"/api/issues/{issue_id}", json={"assigned_to": admin_a.id}).status_code == 422

            # Assigning Eve auto-adds Eve to project_members.
            assert admin_a_c.patch(f"/api/issues/{issue_id}", json={"assigned_to": eve.id}).status_code == 200
            member_ids = [m["employee_id"] for m in admin_a_c.get(f"/api/projects/{proj_a.id}/members").json()]
            assert eve.id in member_ids

            # Same-assignee & same-status no-op creates no extra activity.
            act_count = len(admin_a_c.get(f"/api/issues/{issue_id}").json()["activities"])
            assert admin_a_c.patch(f"/api/issues/{issue_id}", json={"assigned_to": eve.id, "status": "Open"}).status_code == 200
            assert len(admin_a_c.get(f"/api/issues/{issue_id}").json()["activities"]) == act_count

            # Company B employee gets 404 on every Company A issue endpoint.
            assert carol_b_c.get(f"/api/projects/{proj_a.id}/issues").status_code == 404
            assert carol_b_c.post(f"/api/projects/{proj_a.id}/issues", json={"title": "Cross"}).status_code == 404
            assert carol_b_c.get(f"/api/issues/{issue_id}").status_code == 404
            assert carol_b_c.patch(f"/api/issues/{issue_id}", json={"status": "Closed"}).status_code == 404
            assert carol_b_c.post(f"/api/issues/{issue_id}/reopen").status_code == 404
            assert carol_b_c.post(f"/api/issues/{issue_id}/comments", json={"body": "Nope"}).status_code == 404

            # Blank comment rejected (422); self-mention & unknown username ignored cleanly.
            assert alice_c.post(f"/api/issues/{issue_id}/comments", json={"body": "   "}).status_code == 422
            alice_c.post("/api/notifications/read-all")
            assert alice_c.post(
                f"/api/issues/{issue_id}/comments",
                json={"body": "Self @iss_alice and @does_not_exist"},
            ).status_code == 201
            assert alice_c.get("/api/notifications/unread-count").json() == {"unread_count": 0}

            # Close & reopen as Super Admin (clears resolved_at and closed_at).
            closed = super_c.patch(f"/api/issues/{issue_id}", json={"status": "Closed"})
            assert closed.status_code == 200
            assert closed.json()["resolved_at"] is not None
            assert closed.json()["closed_at"] is not None

            reopened = super_c.post(f"/api/issues/{issue_id}/reopen")
            assert reopened.status_code == 200
            assert reopened.json()["status"] == "Open"
            assert reopened.json()["resolved_at"] is None
            assert reopened.json()["closed_at"] is None

            # Combined filter + invalid enum check.
            assert len(super_c.get(f"/api/projects/{proj_a.id}/issues?status=Open&severity=High").json()) == 1
            assert super_c.get(f"/api/projects/{proj_a.id}/issues?status=Invalid").status_code == 422
    finally:
        app.dependency_overrides.clear()
