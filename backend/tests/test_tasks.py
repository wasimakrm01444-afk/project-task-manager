from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.dates import get_today_ist
from app.models import Employee, Task, TaskPriority, TaskStatus


def _create_project(client: TestClient, name: str = "Demo Project") -> dict:
    resp = client.post(
        "/api/projects",
        json={"name": name, "description": "Project for task tests."},
    )
    assert resp.status_code == 201
    return resp.json()


def _create_employee(
    client: TestClient,
    name: str = "Aarav Sharma",
    email: str = "aarav@example.com",
) -> dict:
    resp = client.post(
        "/api/employees",
        json={"name": name, "email": email, "role": "Developer"},
    )
    assert resp.status_code == 201
    return resp.json()


def test_list_tasks_for_empty_and_missing_project(client: TestClient) -> None:
    project = _create_project(client, name="Empty Project")

    empty_resp = client.get(f"/api/projects/{project['id']}/tasks")
    assert empty_resp.status_code == 200
    assert empty_resp.json() == []

    missing_resp = client.get("/api/projects/9999/tasks")
    assert missing_resp.status_code == 404
    assert missing_resp.json() == {"detail": "Project with id 9999 not found."}


def test_create_task_without_description_uses_empty_string(client: TestClient) -> None:
    project = _create_project(client)

    resp = client.post(
        "/api/tasks",
        json={"project_id": project["id"], "title": "  Quick task  "},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "Quick task"
    assert data["description"] == ""
    assert data["status"] == "Todo"
    assert data["priority"] == "Medium"
    assert data["assigned_to"] is None
    assert data["due_date"] is None
    assert data["is_overdue"] is False


def test_create_list_get_and_delete_task(client: TestClient) -> None:
    project = _create_project(client)
    employee = _create_employee(client)
    today = get_today_ist()

    create_resp = client.post(
        "/api/tasks",
        json={
            "project_id": project["id"],
            "assigned_to": employee["id"],
            "title": "  Build API  ",
            "description": "  Create task endpoints.  ",
            "status": "In Progress",
            "priority": "High",
            "due_date": today.isoformat(),
        },
    )
    assert create_resp.status_code == 201
    task = create_resp.json()
    task_id = task["id"]
    assert task["title"] == "Build API"
    assert task["description"] == "Create task endpoints."
    assert task["status"] == "In Progress"
    assert task["priority"] == "High"
    assert task["due_date"] == today.isoformat()
    assert task["is_overdue"] is False

    list_resp = client.get(f"/api/projects/{project['id']}/tasks")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    get_resp = client.get(f"/api/tasks/{task_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == task_id

    delete_resp = client.delete(f"/api/tasks/{task_id}")
    assert delete_resp.status_code == 204

    after_delete = client.get(f"/api/tasks/{task_id}")
    assert after_delete.status_code == 404
    assert after_delete.json() == {"detail": f"Task with id {task_id} not found."}


def test_create_task_errors(client: TestClient) -> None:
    project = _create_project(client)
    yesterday = (get_today_ist() - timedelta(days=1)).isoformat()

    missing_project = client.post(
        "/api/tasks",
        json={"project_id": 9999, "title": "Orphan task"},
    )
    assert missing_project.status_code == 404

    missing_employee = client.post(
        "/api/tasks",
        json={"project_id": project["id"], "assigned_to": 9999, "title": "Bad assignee"},
    )
    assert missing_employee.status_code == 404

    blank_title = client.post(
        "/api/tasks",
        json={"project_id": project["id"], "title": "   "},
    )
    assert blank_title.status_code == 422

    null_description = client.post(
        "/api/tasks",
        json={"project_id": project["id"], "title": "Valid", "description": None},
    )
    assert null_description.status_code == 422

    bad_status = client.post(
        "/api/tasks",
        json={"project_id": project["id"], "title": "Valid", "status": "Done"},
    )
    assert bad_status.status_code == 422

    bad_priority = client.post(
        "/api/tasks",
        json={"project_id": project["id"], "title": "Valid", "priority": "Urgent"},
    )
    assert bad_priority.status_code == 422

    past_due = client.post(
        "/api/tasks",
        json={"project_id": project["id"], "title": "Late", "due_date": yesterday},
    )
    assert past_due.status_code == 422
    assert "past" in past_due.json()["detail"].lower()


def test_partial_update_status_and_assignment(client: TestClient) -> None:
    project = _create_project(client)
    emp1 = _create_employee(client, name="One", email="one@example.com")
    emp2 = _create_employee(client, name="Two", email="two@example.com")

    created = client.post(
        "/api/tasks",
        json={
            "project_id": project["id"],
            "title": "Initial Title",
            "description": "Keep this description",
            "priority": "High",
        },
    ).json()
    task_id = created["id"]

    # Assign and move to In Progress; omitted fields stay unchanged.
    resp1 = client.patch(
        f"/api/tasks/{task_id}",
        json={"assigned_to": emp1["id"], "status": "In Progress"},
    )
    assert resp1.status_code == 200
    assert resp1.json()["assigned_to"] == emp1["id"]
    assert resp1.json()["status"] == "In Progress"
    assert resp1.json()["title"] == "Initial Title"
    assert resp1.json()["description"] == "Keep this description"
    assert resp1.json()["priority"] == "High"

    # Reassign to emp2.
    resp2 = client.patch(f"/api/tasks/{task_id}", json={"assigned_to": emp2["id"]})
    assert resp2.status_code == 200
    assert resp2.json()["assigned_to"] == emp2["id"]

    # Unassign with explicit null.
    resp3 = client.patch(f"/api/tasks/{task_id}", json={"assigned_to": None})
    assert resp3.status_code == 200
    assert resp3.json()["assigned_to"] is None

    # Assigning to missing employee fails with 404.
    missing_emp = client.patch(f"/api/tasks/{task_id}", json={"assigned_to": 9999})
    assert missing_emp.status_code == 404

    # Explicit null on description, status, priority, or title returns 422.
    for bad_payload in (
        {"title": None},
        {"title": "   "},
        {"description": None},
        {"status": None},
        {"priority": None},
    ):
        bad_resp = client.patch(f"/api/tasks/{task_id}", json=bad_payload)
        assert bad_resp.status_code == 422


def test_overdue_and_due_date_rules(client: TestClient, db_session: Session) -> None:
    project = _create_project(client)
    today = get_today_ist()
    yesterday = today - timedelta(days=1)
    two_days_ago = today - timedelta(days=2)

    # Insert an already overdue task directly in the test DB.
    overdue_task = Task(
        project_id=project["id"],
        title="Already Overdue",
        description="Needs editing",
        status=TaskStatus.IN_PROGRESS,
        priority=TaskPriority.HIGH,
        due_date=two_days_ago,
    )
    db_session.add(overdue_task)
    db_session.commit()
    db_session.refresh(overdue_task)

    # Editing without changing due_date succeeds and keeps is_overdue=True.
    edit_resp = client.patch(
        f"/api/tasks/{overdue_task.id}",
        json={"title": "Already Overdue (Updated)"},
    )
    assert edit_resp.status_code == 200
    assert edit_resp.json()["is_overdue"] is True
    assert edit_resp.json()["due_date"] == two_days_ago.isoformat()

    # Sending the exact same past due_date also succeeds.
    same_date_resp = client.patch(
        f"/api/tasks/{overdue_task.id}",
        json={"due_date": two_days_ago.isoformat()},
    )
    assert same_date_resp.status_code == 200

    # Changing due_date to a different past date fails with 422.
    change_to_past = client.patch(
        f"/api/tasks/{overdue_task.id}",
        json={"due_date": yesterday.isoformat()},
    )
    assert change_to_past.status_code == 422

    # Completing an overdue task clears is_overdue.
    complete_resp = client.patch(
        f"/api/tasks/{overdue_task.id}",
        json={"status": "Completed"},
    )
    assert complete_resp.status_code == 200
    assert complete_resp.json()["is_overdue"] is False

    # Re-opening and clearing due_date with null also yields is_overdue=False.
    clear_resp = client.patch(
        f"/api/tasks/{overdue_task.id}",
        json={"status": "Todo", "due_date": None},
    )
    assert clear_resp.status_code == 200
    assert clear_resp.json()["due_date"] is None
    assert clear_resp.json()["is_overdue"] is False


def test_project_cascade_delete_and_employee_set_null(
    client: TestClient,
    db_session: Session,
) -> None:
    project = _create_project(client, name="Cascade Project")
    employee = _create_employee(client, name="Temp Worker", email="temp@example.com")

    task = client.post(
        "/api/tasks",
        json={
            "project_id": project["id"],
            "assigned_to": employee["id"],
            "title": "Linked task",
        },
    ).json()
    task_id = task["id"]

    # Deleting employee sets tasks.assigned_to to NULL instead of deleting the task.
    db_emp = db_session.get(Employee, employee["id"])
    db_session.delete(db_emp)
    db_session.commit()

    after_emp_delete = client.get(f"/api/tasks/{task_id}")
    assert after_emp_delete.status_code == 200
    assert after_emp_delete.json()["assigned_to"] is None

    # Deleting project cascades and deletes the task too.
    del_project = client.delete(f"/api/projects/{project['id']}")
    assert del_project.status_code == 204
    assert client.get(f"/api/tasks/{task_id}").status_code == 404


def test_task_not_found_on_update_and_delete(client: TestClient) -> None:
    assert client.get("/api/tasks/9999").status_code == 404
    assert client.patch("/api/tasks/9999", json={"title": "Nope"}).status_code == 404
    assert client.delete("/api/tasks/9999").status_code == 404
