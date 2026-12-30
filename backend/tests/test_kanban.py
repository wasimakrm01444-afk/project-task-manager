from collections.abc import Generator
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dates import get_today_ist
from app.core.security import hash_password
from app.main import app
from app.models import (
    Company,
    Employee,
    Notification,
    Project,
    Task,
    TaskPriority,
    TaskStatus,
)


def _login_client(db_session: Session, username: str, password: str) -> TestClient:
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    return client


def _seed_kanban_world(db_session: Session):
    comp_a = Company(name="Kanban Alpha")
    comp_b = Company(name="Kanban Beta")
    db_session.add_all([comp_a, comp_b])
    db_session.flush()

    admin_a = Employee(
        company_id=comp_a.id,
        name="Admin A",
        username="k_admin_a",
        email="k_admin_a@example.com",
        role="Admin",
        is_admin=True,
        password_hash=hash_password("PassAlpha123"),
    )
    alice = Employee(
        company_id=comp_a.id,
        name="Alice",
        username="k_alice",
        email="k_alice@example.com",
        role="Developer",
        is_admin=False,
        password_hash=hash_password("PassAlpha123"),
    )
    bob = Employee(
        company_id=comp_a.id,
        name="Bob",
        username="k_bob",
        email="k_bob@example.com",
        role="QA",
        is_admin=False,
        password_hash=hash_password("PassAlpha123"),
    )
    admin_b = Employee(
        company_id=comp_b.id,
        name="Admin B",
        username="k_admin_b",
        email="k_admin_b@example.com",
        role="Admin",
        is_admin=True,
        password_hash=hash_password("PassBeta123"),
    )
    carol = Employee(
        company_id=comp_b.id,
        name="Carol",
        username="k_carol",
        email="k_carol@example.com",
        role="Developer",
        is_admin=False,
        password_hash=hash_password("PassBeta123"),
    )
    proj_a = Project(company_id=comp_a.id, name="Alpha Board", description="A")
    proj_b = Project(company_id=comp_b.id, name="Beta Board", description="B")
    db_session.add_all([admin_a, alice, bob, admin_b, carol, proj_a, proj_b])
    db_session.commit()
    return comp_a, comp_b, admin_a, alice, bob, admin_b, carol, proj_a, proj_b


def _column_order(db_session: Session, project_id: int, status: TaskStatus) -> list[tuple[int, int]]:
    rows = list(
        db_session.scalars(
            select(Task)
            .where(Task.project_id == project_id, Task.status == status)
            .order_by(Task.position.asc(), Task.id.asc())
        ).all()
    )
    return [(row.id, row.position) for row in rows]


def test_review_status_counts_and_overdue_rule(
    auth_client: TestClient,
    employee_client: TestClient,
    test_user: Employee,
    db_session: Session,
) -> None:
    today = get_today_ist()
    project = Project(company_id=test_user.company_id, name="Review Project", description="Demo")
    db_session.add(project)
    db_session.flush()

    overdue_review = Task(
        project_id=project.id,
        assigned_to=test_user.id,
        title="Needs review",
        description="",
        status=TaskStatus.REVIEW,
        priority=TaskPriority.HIGH,
        position=0,
        due_date=today - timedelta(days=1),
    )
    db_session.add(overdue_review)
    db_session.commit()

    # Review is NOT Completed, so past due_date is overdue.
    fetched = auth_client.get(f"/api/tasks/{overdue_review.id}")
    assert fetched.status_code == 200
    assert fetched.json()["status"] == "Review"
    assert fetched.json()["is_overdue"] is True

    # Admin dashboard counts Review separately.
    dash = auth_client.get("/api/dashboard").json()
    assert dash["status_counts"] == {"todo": 0, "in_progress": 0, "review": 1, "completed": 0}
    assert dash["overdue_tasks"] == 1

    # Employee dashboard counts Review separately (not folded into Todo).
    my_dash = employee_client.get("/api/dashboard/me").json()
    assert my_dash["status_counts"] == {"todo": 0, "in_progress": 0, "review": 1, "completed": 0}
    assert my_dash["overdue_tasks"] == 1

    # Progress counts Review separately in status_counts and per_employee.
    prog = auth_client.get("/api/progress").json()
    assert prog["status_counts"] == {"todo": 0, "in_progress": 0, "review": 1, "completed": 0}
    by_name = {row["name"]: row for row in prog["per_employee"]}
    assert by_name[test_user.name]["review"] == 1
    assert by_name[test_user.name]["todo"] == 0
    assert by_name[test_user.name]["overdue"] == 1

    # Moving Completed -> Review clears completed_at and marks overdue again.
    done = auth_client.patch(
        f"/api/tasks/{overdue_review.id}/move",
        json={"status": "Completed", "position": 0},
    ).json()
    assert done["completed_at"] is not None
    assert done["is_overdue"] is False

    reopened = auth_client.patch(
        f"/api/tasks/{overdue_review.id}/move",
        json={"status": "Review", "position": 0},
    ).json()
    assert reopened["completed_at"] is None
    assert reopened["is_overdue"] is True


def test_create_reorder_move_notifications_and_completed_at(db_session: Session) -> None:
    _ca, _cb, admin_a, alice, _bob, _admin_b, _carol, proj_a, _proj_b = _seed_kanban_world(db_session)
    admin_client = _login_client(db_session, "k_admin_a", "PassAlpha123")
    alice_client = _login_client(db_session, "k_alice", "PassAlpha123")
    try:
        t1 = admin_client.post(
            "/api/tasks",
            json={"project_id": proj_a.id, "assigned_to": alice.id, "title": "T1"},
        ).json()
        t2 = admin_client.post(
            "/api/tasks",
            json={"project_id": proj_a.id, "assigned_to": alice.id, "title": "T2"},
        ).json()
        t3 = admin_client.post(
            "/api/tasks",
            json={"project_id": proj_a.id, "assigned_to": alice.id, "title": "T3"},
        ).json()
        assert (t1["position"], t2["position"], t3["position"]) == (0, 1, 2)

        # Clear initial assignment notifications so we can assert move behavior cleanly.
        assert alice_client.post("/api/notifications/read-all").status_code == 200
        before_notif_count = len(db_session.scalars(select(Notification)).all())

        # Reorder within Todo: T3 to position 0 -> [T3, T1, T2]. Must send NO notifications.
        reorder_resp = admin_client.patch(
            f"/api/tasks/{t3['id']}/move",
            json={"status": "Todo", "position": 0},
        )
        assert reorder_resp.status_code == 200
        assert reorder_resp.json()["position"] == 0
        assert _column_order(db_session, proj_a.id, TaskStatus.TODO) == [
            (t3["id"], 0),
            (t1["id"], 1),
            (t2["id"], 2),
        ]
        assert len(db_session.scalars(select(Notification)).all()) == before_notif_count

        # Move T1 from Todo -> Completed: sets completed_at, reindexes Todo, notifies Alice.
        comp_resp = admin_client.patch(
            f"/api/tasks/{t1['id']}/move",
            json={"status": "Completed", "position": 0},
        )
        assert comp_resp.status_code == 200
        assert comp_resp.json()["status"] == "Completed"
        assert comp_resp.json()["completed_at"] is not None
        assert _column_order(db_session, proj_a.id, TaskStatus.TODO) == [
            (t3["id"], 0),
            (t2["id"], 1),
        ]
        assert _column_order(db_session, proj_a.id, TaskStatus.COMPLETED) == [
            (t1["id"], 0),
        ]
        assert alice_client.get("/api/notifications/unread-count").json() == {"unread_count": 1}

        # Reordering T1 inside Completed must NOT change completed_at or send notification.
        orig_completed_at = comp_resp.json()["completed_at"]
        same_col_done = admin_client.patch(
            f"/api/tasks/{t1['id']}/move",
            json={"status": "Completed", "position": 0},
        )
        assert same_col_done.status_code == 200
        assert same_col_done.json()["completed_at"] == orig_completed_at
        assert alice_client.get("/api/notifications/unread-count").json() == {"unread_count": 1}

        # Alice moves T1 from Completed -> Review: clears completed_at and notifies Admin A.
        rev_resp = alice_client.patch(
            f"/api/tasks/{t1['id']}/move",
            json={"status": "Review", "position": 0},
        )
        assert rev_resp.status_code == 200
        assert rev_resp.json()["status"] == "Review"
        assert rev_resp.json()["completed_at"] is None
        assert admin_client.get("/api/notifications/unread-count").json() == {"unread_count": 1}

        # Delete T3 from Todo -> T2 reindexed to 0.
        assert admin_client.delete(f"/api/tasks/{t3['id']}").status_code == 204
        assert _column_order(db_session, proj_a.id, TaskStatus.TODO) == [(t2["id"], 0)]
    finally:
        admin_client.close()
        alice_client.close()
        app.dependency_overrides.clear()


def test_filtered_board_reordering_preserves_hidden_task_positions(db_session: Session) -> None:
    _ca, _cb, _admin_a, alice, bob, _admin_b, _carol, proj_a, _proj_b = _seed_kanban_world(db_session)
    admin_client = _login_client(db_session, "k_admin_a", "PassAlpha123")
    try:
        # Column order: [A(Alice,0), B(Bob,1), C(Alice,2), D(Bob,3), E(Alice,4)]
        items = []
        for idx, (title, assignee_id, prio) in enumerate(
            [
                ("A", alice.id, TaskPriority.LOW),
                ("B", bob.id, TaskPriority.HIGH),
                ("C", alice.id, TaskPriority.HIGH),
                ("D", bob.id, TaskPriority.LOW),
                ("E", alice.id, TaskPriority.MEDIUM),
            ]
        ):
            t = Task(
                project_id=proj_a.id,
                assigned_to=assignee_id,
                title=title,
                description="",
                status=TaskStatus.IN_PROGRESS,
                priority=prio,
                position=idx,
            )
            db_session.add(t)
            items.append(t)
        db_session.commit()
        a, b, c, d, e = items

        # Filter by Alice & sort by position returns [A, C, E].
        filtered = admin_client.get(
            f"/api/projects/{proj_a.id}/tasks",
            params={"assigned_to": alice.id, "sort_by": "position", "sort_order": "asc"},
        )
        assert [t["title"] for t in filtered.json()] == ["A", "C", "E"]

        # Priority filter works too.
        high_only = admin_client.get(
            f"/api/projects/{proj_a.id}/tasks",
            params={"priority": "High", "sort_by": "position", "sort_order": "asc"},
        )
        assert [t["title"] for t in high_only.json()] == ["B", "C"]

        # Filtered drag: move E before C -> full order becomes [A, B, E, C, D].
        move1 = admin_client.patch(
            f"/api/tasks/{e.id}/move",
            json={"status": "In Progress", "before_task_id": c.id},
        )
        assert move1.status_code == 200
        assert _column_order(db_session, proj_a.id, TaskStatus.IN_PROGRESS) == [
            (a.id, 0),
            (b.id, 1),
            (e.id, 2),
            (c.id, 3),
            (d.id, 4),
        ]

        # Filtered drag to end of Alice's list: move A after C -> [B, E, C, A, D].
        move2 = admin_client.patch(
            f"/api/tasks/{a.id}/move",
            json={"status": "In Progress", "after_task_id": c.id},
        )
        assert move2.status_code == 200
        assert _column_order(db_session, proj_a.id, TaskStatus.IN_PROGRESS) == [
            (b.id, 0),
            (e.id, 1),
            (c.id, 2),
            (a.id, 3),
            (d.id, 4),
        ]
    finally:
        admin_client.close()
        app.dependency_overrides.clear()


def test_move_permissions_isolation_and_failed_move_leaves_db_unchanged(
    client: TestClient,
    db_session: Session,
) -> None:
    _ca, _cb, _admin_a, alice, bob, _admin_b, carol, proj_a, proj_b = _seed_kanban_world(db_session)

    t_alice = Task(
        project_id=proj_a.id,
        assigned_to=alice.id,
        title="Alice task",
        description="",
        status=TaskStatus.TODO,
        priority=TaskPriority.MEDIUM,
        position=0,
    )
    t_bob = Task(
        project_id=proj_a.id,
        assigned_to=bob.id,
        title="Bob task",
        description="",
        status=TaskStatus.TODO,
        priority=TaskPriority.LOW,
        position=1,
    )
    t_unassigned = Task(
        project_id=proj_a.id,
        assigned_to=None,
        title="Unassigned task",
        description="",
        status=TaskStatus.TODO,
        priority=TaskPriority.HIGH,
        position=2,
    )
    t_beta = Task(
        project_id=proj_b.id,
        assigned_to=carol.id,
        title="Beta task",
        description="",
        status=TaskStatus.TODO,
        priority=TaskPriority.HIGH,
        position=0,
    )
    db_session.add_all([t_alice, t_bob, t_unassigned, t_beta])
    db_session.commit()

    # Unauthenticated -> 401.
    assert client.patch(
        f"/api/tasks/{t_alice.id}/move",
        json={"status": "In Progress", "position": 0},
    ).status_code == 401

    admin_a_client = _login_client(db_session, "k_admin_a", "PassAlpha123")
    alice_client = _login_client(db_session, "k_alice", "PassAlpha123")
    try:
        # Employee cannot move Bob's task or unassigned task -> 403.
        assert alice_client.patch(
            f"/api/tasks/{t_bob.id}/move",
            json={"status": "Review", "position": 0},
        ).status_code == 403
        assert alice_client.patch(
            f"/api/tasks/{t_unassigned.id}/move",
            json={"status": "Review", "position": 0},
        ).status_code == 403

        # Other company's task returns 404 for both admin and employee.
        assert admin_a_client.patch(
            f"/api/tasks/{t_beta.id}/move",
            json={"status": "Review", "position": 0},
        ).status_code == 404
        assert alice_client.patch(
            f"/api/tasks/{t_beta.id}/move",
            json={"status": "Review", "position": 0},
        ).status_code == 404

        # Invalid anchors / payloads return 422 and leave DB untouched.
        assert admin_a_client.patch(
            f"/api/tasks/{t_alice.id}/move",
            json={"status": "Todo", "before_task_id": t_alice.id},
        ).status_code == 422
        assert admin_a_client.patch(
            f"/api/tasks/{t_alice.id}/move",
            json={"status": "Todo", "before_task_id": t_bob.id, "after_task_id": t_unassigned.id},
        ).status_code == 422
        assert admin_a_client.patch(
            f"/api/tasks/{t_alice.id}/move",
            json={"status": "Review", "before_task_id": t_beta.id},
        ).status_code == 422
        assert admin_a_client.patch(
            f"/api/tasks/{t_alice.id}/move",
            json={"status": "Todo", "position": -1},
        ).status_code == 422

        assert _column_order(db_session, proj_a.id, TaskStatus.TODO) == [
            (t_alice.id, 0),
            (t_bob.id, 1),
            (t_unassigned.id, 2),
        ]

        # Employee CAN move own task.
        ok = alice_client.patch(
            f"/api/tasks/{t_alice.id}/move",
            json={"status": "In Progress", "position": 0},
        )
        assert ok.status_code == 200
        assert ok.json()["status"] == "In Progress"

        # Admin CAN move any task in their company.
        ok_admin = admin_a_client.patch(
            f"/api/tasks/{t_bob.id}/move",
            json={"status": "Review", "position": 0},
        )
        assert ok_admin.status_code == 200
        assert ok_admin.json()["status"] == "Review"
    finally:
        admin_a_client.close()
        alice_client.close()
        app.dependency_overrides.clear()
