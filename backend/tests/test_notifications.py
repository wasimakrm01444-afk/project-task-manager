from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import hash_password
from app.main import app
from app.models import (
    Company,
    Employee,
    Notification,
    NotificationType,
    Project,
    Task,
    TaskPriority,
    TaskStatus,
)
from app.services.notification_service import NotificationService


def _login_client(db_session: Session, username: str, password: str) -> TestClient:
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    return client


def _seed_users_and_projects(db_session: Session):
    comp_a = Company(name="Notify Alpha")
    comp_b = Company(name="Notify Beta")
    db_session.add_all([comp_a, comp_b])
    db_session.flush()

    admin_a = Employee(
        company_id=comp_a.id,
        name="Admin A",
        username="n_admin_a",
        email="n_admin_a@example.com",
        role="Admin",
        is_admin=True,
        is_super_admin=False,
        password_hash=hash_password("PassAlpha123"),
    )
    emp_a1 = Employee(
        company_id=comp_a.id,
        name="Alice A",
        username="n_alice_a",
        email="n_alice_a@example.com",
        role="Developer",
        is_admin=False,
        is_super_admin=False,
        password_hash=hash_password("PassAlpha123"),
    )
    emp_a2 = Employee(
        company_id=comp_a.id,
        name="Bob A",
        username="n_bob_a",
        email="n_bob_a@example.com",
        role="QA",
        is_admin=False,
        is_super_admin=False,
        password_hash=hash_password("PassAlpha123"),
    )
    admin_b = Employee(
        company_id=comp_b.id,
        name="Admin B",
        username="n_admin_b",
        email="n_admin_b@example.com",
        role="Admin",
        is_admin=True,
        is_super_admin=False,
        password_hash=hash_password("PassBeta123"),
    )
    emp_b = Employee(
        company_id=comp_b.id,
        name="Carol B",
        username="n_carol_b",
        email="n_carol_b@example.com",
        role="Developer",
        is_admin=False,
        is_super_admin=False,
        password_hash=hash_password("PassBeta123"),
    )
    proj_a = Project(company_id=comp_a.id, name="Alpha Board", description="A")
    proj_b = Project(company_id=comp_b.id, name="Beta Board", description="B")
    db_session.add_all([admin_a, emp_a1, emp_a2, admin_b, emp_b, proj_a, proj_b])
    db_session.commit()
    return comp_a, comp_b, admin_a, emp_a1, emp_a2, admin_b, emp_b, proj_a, proj_b


def test_task_assign_and_reassign_notifications_and_no_noop(db_session: Session) -> None:
    _ca, _cb, admin_a, alice, bob, _admin_b, _carol, proj_a, _proj_b = _seed_users_and_projects(db_session)

    admin_client = _login_client(db_session, "n_admin_a", "PassAlpha123")
    alice_client = _login_client(db_session, "n_alice_a", "PassAlpha123")
    bob_client = _login_client(db_session, "n_bob_a", "PassAlpha123")
    try:
        # Assigning on task create creates TASK_ASSIGNED for Alice only (not actor Admin A).
        resp = admin_client.post(
            "/api/tasks",
            json={"project_id": proj_a.id, "assigned_to": alice.id, "title": "Build API"},
        )
        assert resp.status_code == 201
        task_id = resp.json()["id"]

        assert admin_client.get("/api/notifications/unread-count").json() == {"unread_count": 0}
        alice_list = alice_client.get("/api/notifications").json()
        assert alice_list["unread_count"] == 1
        assert alice_list["total"] == 1
        assert alice_list["items"][0]["type"] == "TASK_ASSIGNED"
        assert alice_list["items"][0]["task_id"] == task_id
        assert alice_list["items"][0]["project_id"] == proj_a.id
        assert "assigned you" in alice_list["items"][0]["message"]

        # Re-sending the same assignee must NOT create a duplicate notification.
        assert admin_client.patch(f"/api/tasks/{task_id}", json={"assigned_to": alice.id}).status_code == 200
        assert alice_client.get("/api/notifications/unread-count").json() == {"unread_count": 1}

        # Reassigning to Bob creates TASK_REASSIGNED for Bob (and not for Admin A).
        assert admin_client.patch(f"/api/tasks/{task_id}", json={"assigned_to": bob.id}).status_code == 200
        bob_list = bob_client.get("/api/notifications").json()
        assert bob_list["unread_count"] == 1
        assert bob_list["items"][0]["type"] == "TASK_REASSIGNED"
        assert "reassigned you" in bob_list["items"][0]["message"]
        assert admin_client.get("/api/notifications/unread-count").json() == {"unread_count": 0}

        # Unassigning sends no assignment notification.
        assert admin_client.patch(f"/api/tasks/{task_id}", json={"assigned_to": None}).status_code == 200
        assert bob_client.get("/api/notifications/unread-count").json() == {"unread_count": 1}
    finally:
        admin_client.close()
        alice_client.close()
        bob_client.close()
        app.dependency_overrides.clear()


def test_status_change_notifies_assignee_and_company_admins_never_actor(
    db_session: Session,
) -> None:
    _ca, _cb, admin_a, alice, _bob, admin_b, _carol, proj_a, _proj_b = _seed_users_and_projects(db_session)
    task = Task(
        project_id=proj_a.id,
        assigned_to=alice.id,
        title="Verify login",
        description="",
        status=TaskStatus.TODO,
        priority=TaskPriority.MEDIUM,
    )
    db_session.add(task)
    db_session.commit()

    admin_client = _login_client(db_session, "n_admin_a", "PassAlpha123")
    alice_client = _login_client(db_session, "n_alice_a", "PassAlpha123")
    admin_b_client = _login_client(db_session, "n_admin_b", "PassBeta123")
    try:
        # Sending the SAME status must create no notification.
        assert alice_client.patch(f"/api/tasks/{task.id}", json={"status": "Todo"}).status_code == 200
        assert admin_client.get("/api/notifications/unread-count").json() == {"unread_count": 0}

        # Alice changes status -> Company A admin notified, Alice (actor) NOT notified, Company B admin NOT notified.
        assert alice_client.patch(f"/api/tasks/{task.id}", json={"status": "In Progress"}).status_code == 200
        assert alice_client.get("/api/notifications/unread-count").json() == {"unread_count": 0}
        assert admin_b_client.get("/api/notifications/unread-count").json() == {"unread_count": 0}

        admin_notifs = admin_client.get("/api/notifications").json()
        assert admin_notifs["unread_count"] == 1
        assert admin_notifs["items"][0]["type"] == "TASK_STATUS_CHANGED"
        assert "Todo to In Progress" in admin_notifs["items"][0]["message"]

        # Admin A changes status -> Alice notified, Admin A (actor) NOT notified.
        assert admin_client.patch(f"/api/tasks/{task.id}", json={"status": "Completed"}).status_code == 200
        assert admin_client.get("/api/notifications/unread-count").json() == {"unread_count": 1}
        alice_notifs = alice_client.get("/api/notifications").json()
        assert alice_notifs["unread_count"] == 1
        assert alice_notifs["items"][0]["type"] == "TASK_STATUS_CHANGED"
        assert "In Progress to Completed" in alice_notifs["items"][0]["message"]
    finally:
        admin_client.close()
        alice_client.close()
        admin_b_client.close()
        app.dependency_overrides.clear()


def test_users_cannot_read_or_mark_another_users_notifications(db_session: Session) -> None:
    _ca, _cb, _admin_a, alice, bob, _admin_b, _carol, proj_a, _proj_b = _seed_users_and_projects(db_session)

    admin_client = _login_client(db_session, "n_admin_a", "PassAlpha123")
    alice_client = _login_client(db_session, "n_alice_a", "PassAlpha123")
    bob_client = _login_client(db_session, "n_bob_a", "PassAlpha123")
    try:
        # Create two notifications for Alice.
        admin_client.post(
            "/api/tasks",
            json={"project_id": proj_a.id, "assigned_to": alice.id, "title": "First"},
        )
        admin_client.post(
            "/api/tasks",
            json={"project_id": proj_a.id, "assigned_to": alice.id, "title": "Second"},
        )

        alice_items = alice_client.get("/api/notifications").json()["items"]
        assert len(alice_items) == 2
        alice_notif_id = alice_items[0]["id"]

        # Bob sees none, even if he passes a forged recipient_id query param.
        bob_list = bob_client.get(f"/api/notifications?recipient_id={alice.id}").json()
        assert bob_list["total"] == 0
        assert bob_list["items"] == []
        assert bob_client.get("/api/notifications/unread-count").json() == {"unread_count": 0}

        # Bob cannot mark Alice's notification read (returns 404).
        assert bob_client.patch(f"/api/notifications/{alice_notif_id}/read").status_code == 404
        assert bob_client.post("/api/notifications/read-all").json() == {
            "updated_count": 0,
            "unread_count": 0,
        }
        assert alice_client.get("/api/notifications/unread-count").json() == {"unread_count": 2}

        # Alice marks one read, then marks all read.
        one = alice_client.patch(f"/api/notifications/{alice_notif_id}/read")
        assert one.status_code == 200
        assert one.json()["is_read"] is True
        assert alice_client.get("/api/notifications/unread-count").json() == {"unread_count": 1}

        unread_page = alice_client.get("/api/notifications?unread_only=true").json()
        assert unread_page["total"] == 1

        all_read = alice_client.post("/api/notifications/read-all")
        assert all_read.status_code == 200
        assert all_read.json() == {"updated_count": 1, "unread_count": 0}
        assert alice_client.get("/api/notifications/unread-count").json() == {"unread_count": 0}
    finally:
        admin_client.close()
        alice_client.close()
        bob_client.close()
        app.dependency_overrides.clear()


def test_reusable_service_helpers_enforce_company_boundary_and_dedupe(
    db_session: Session,
) -> None:
    _ca, _cb, admin_a, alice, _bob, _admin_b, carol_b, proj_a, _proj_b = _seed_users_and_projects(db_session)
    service = NotificationService(db_session)

    # Issue raised: excludes actor (admin_a), excludes cross-company (carol_b), dedupes Alice.
    service.notify_issue_raised(
        project=proj_a,
        actor=admin_a,
        recipients=[admin_a, alice, alice, carol_b],
        issue_title="Login timeout",
    )
    # Issue assigned: cross-company assignee skipped.
    service.notify_issue_assigned(
        project=proj_a,
        actor=admin_a,
        assignee=carol_b,
        issue_title="Cross-company",
    )
    # Comment mention: notifies Alice only (never actor or Carol from Company B).
    service.notify_comment_mention(
        project=proj_a,
        actor=admin_a,
        mentioned_employees=[alice, admin_a, carol_b],
        context_title="API cleanup",
    )
    db_session.commit()

    rows = list(db_session.scalars(select(Notification).order_by(Notification.id.asc())).all())
    assert [(r.recipient_id, r.type) for r in rows] == [
        (alice.id, NotificationType.ISSUE_RAISED),
        (alice.id, NotificationType.COMMENT_MENTION),
    ]


def test_notifications_pagination_and_atomic_rollback(db_session: Session) -> None:
    _ca, _cb, _admin_a, alice, _bob, _admin_b, _carol, proj_a, _proj_b = _seed_users_and_projects(db_session)

    admin_client = _login_client(db_session, "n_admin_a", "PassAlpha123")
    alice_client = _login_client(db_session, "n_alice_a", "PassAlpha123")
    try:
        # Invalid past due date fails task creation and creates NO notification.
        bad = admin_client.post(
            "/api/tasks",
            json={
                "project_id": proj_a.id,
                "assigned_to": alice.id,
                "title": "Past task",
                "due_date": "2020-01-01",
            },
        )
        assert bad.status_code == 422
        assert alice_client.get("/api/notifications/unread-count").json() == {"unread_count": 0}

        # Create 3 valid tasks -> check page_size=2 pagination.
        for i in range(3):
            assert admin_client.post(
                "/api/tasks",
                json={"project_id": proj_a.id, "assigned_to": alice.id, "title": f"Task {i}"},
            ).status_code == 201

        p1 = alice_client.get("/api/notifications?page=1&page_size=2").json()
        assert p1["total"] == 3
        assert p1["unread_count"] == 3
        assert p1["page"] == 1
        assert p1["page_size"] == 2
        assert p1["total_pages"] == 2
        assert len(p1["items"]) == 2

        p2 = alice_client.get("/api/notifications?page=2&page_size=2").json()
        assert len(p2["items"]) == 1
        assert alice_client.get("/api/notifications?page=0").status_code == 422
        assert alice_client.get("/api/notifications?page_size=200").status_code == 422
    finally:
        admin_client.close()
        alice_client.close()
        app.dependency_overrides.clear()
