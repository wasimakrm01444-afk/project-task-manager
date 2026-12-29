from datetime import timedelta
import smtplib

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.dates import get_today_ist
from app.models import Employee, Project, Task, TaskPriority, TaskStatus
from tests.test_reminders import FakeSMTP


def _seed_alert_tasks(db_session: Session, emp: Employee) -> tuple[Project, Task, Task]:
    today = get_today_ist()
    project = Project(
        company_id=emp.company_id,
        name="Alert Project",
        description="Tasks for alert testing",
    )
    db_session.add(project)
    db_session.flush()

    overdue = Task(
        project_id=project.id,
        assigned_to=emp.id,
        title="Fix overdue bug",
        description="",
        status=TaskStatus.IN_PROGRESS,
        priority=TaskPriority.HIGH,
        due_date=today - timedelta(days=2),
    )
    due_soon = Task(
        project_id=project.id,
        assigned_to=emp.id,
        title="Finish API check",
        description="",
        status=TaskStatus.TODO,
        priority=TaskPriority.MEDIUM,
        due_date=today + timedelta(days=2),
    )
    # Must NOT count: Completed past-due and due in 3 days
    completed_late = Task(
        project_id=project.id,
        assigned_to=emp.id,
        title="Old completed task",
        description="",
        status=TaskStatus.COMPLETED,
        priority=TaskPriority.LOW,
        due_date=today - timedelta(days=4),
    )
    due_later = Task(
        project_id=project.id,
        assigned_to=emp.id,
        title="Future task",
        description="",
        status=TaskStatus.TODO,
        priority=TaskPriority.LOW,
        due_date=today + timedelta(days=3),
    )
    db_session.add_all([overdue, due_soon, completed_late, due_later])
    db_session.commit()
    return project, overdue, due_soon


def test_employee_alert_counts(
    auth_client: TestClient,
    test_user: Employee,
    db_session: Session,
) -> None:
    _seed_alert_tasks(db_session, test_user)

    resp = auth_client.get("/api/employees")
    assert resp.status_code == 200
    emp = next(item for item in resp.json() if item["id"] == test_user.id)
    assert emp["overdue_count"] == 1
    assert emp["due_soon_count"] == 1


def test_employee_alert_requires_login(client: TestClient) -> None:
    resp = client.post("/api/employees/1/alert", json={"message": "Hi"})
    assert resp.status_code == 401


def test_employee_alert_errors(
    auth_client: TestClient,
    test_user: Employee,
) -> None:
    missing = auth_client.post("/api/employees/9999/alert", json={"message": "Please check"})
    assert missing.status_code == 404

    blank = auth_client.post(f"/api/employees/{test_user.id}/alert", json={"message": "   "})
    assert blank.status_code == 422

    too_long = auth_client.post(
        f"/api/employees/{test_user.id}/alert",
        json={"message": "x" * 501},
    )
    assert too_long.status_code == 422

    no_tasks = auth_client.post(
        f"/api/employees/{test_user.id}/alert",
        json={"message": "Please check your board."},
    )
    assert no_tasks.status_code == 422
    assert "no overdue or due-soon" in no_tasks.json()["detail"].lower()


def test_employee_alert_returns_503_when_smtp_missing(
    auth_client: TestClient,
    test_user: Employee,
    db_session: Session,
    monkeypatch,
) -> None:
    _seed_alert_tasks(db_session, test_user)
    monkeypatch.setenv("SMTP_USER", "")
    monkeypatch.setenv("SMTP_PASSWORD", "")
    get_settings.cache_clear()
    try:
        resp = auth_client.post(
            f"/api/employees/{test_user.id}/alert",
            json={"message": "Please review."},
        )
        assert resp.status_code == 503
    finally:
        get_settings.cache_clear()


def test_employee_alert_sends_custom_message_and_tasks_to_db_email(
    auth_client: TestClient,
    test_user: Employee,
    db_session: Session,
    monkeypatch,
) -> None:
    project, overdue, due_soon = _seed_alert_tasks(db_session, test_user)
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USER", "sender@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "fake-app-password")
    get_settings.cache_clear()
    FakeSMTP.should_fail = False
    FakeSMTP.last_instance = None
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)

    try:
        resp = auth_client.post(
            f"/api/employees/{test_user.id}/alert",
            json={"message": "  Please prioritize these today.  ", "email": "evil@example.com"},
        )
        assert resp.status_code == 200
        assert resp.json() == {"detail": f"Alert email sent to {test_user.name}."}

        smtp = FakeSMTP.last_instance
        assert smtp is not None
        assert smtp.starttls_called is True
        msg = smtp.sent_messages[0]
        assert msg["To"] == test_user.email
        body = msg.get_content()
        assert "Please prioritize these today." in body
        assert overdue.title in body
        assert due_soon.title in body
        assert project.name in body
        assert overdue.due_date.isoformat() in body
        assert due_soon.due_date.isoformat() in body
        assert "Old completed task" not in body
        assert "Future task" not in body
    finally:
        get_settings.cache_clear()


def test_employee_alert_returns_502_on_smtp_failure_without_leaking_password(
    auth_client: TestClient,
    test_user: Employee,
    db_session: Session,
    monkeypatch,
) -> None:
    _seed_alert_tasks(db_session, test_user)
    secret_pw = "super-secret-alert-pass"
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USER", "sender@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", secret_pw)
    get_settings.cache_clear()
    FakeSMTP.should_fail = True
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)

    try:
        resp = auth_client.post(
            f"/api/employees/{test_user.id}/alert",
            json={"message": "Please check your tasks."},
        )
        assert resp.status_code == 502
        assert secret_pw not in resp.json()["detail"]
    finally:
        FakeSMTP.should_fail = False
        get_settings.cache_clear()
