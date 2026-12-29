from datetime import timedelta
import smtplib

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.dates import get_today_ist
from app.models import Employee, Project, Task, TaskPriority, TaskStatus


class FakeSMTP:
    """In-memory replacement for smtplib.SMTP used in reminder tests."""

    last_instance = None
    should_fail = False

    def __init__(self, host: str, port: int, timeout: int | float = 15) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout
        self.ehlo_calls = 0
        self.starttls_called = False
        self.login_args = None
        self.sent_messages = []
        FakeSMTP.last_instance = self

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def ehlo(self) -> None:
        self.ehlo_calls += 1

    def starttls(self) -> None:
        self.starttls_called = True

    def login(self, user: str, password: str) -> None:
        if FakeSMTP.should_fail:
            raise smtplib.SMTPAuthenticationError(535, b"Bad credentials")
        self.login_args = (user, password)

    def send_message(self, message) -> None:
        self.sent_messages.append(message)


def _create_overdue_task(
    db_session: Session,
    *,
    assigned_to: int | None,
    status: TaskStatus = TaskStatus.IN_PROGRESS,
    days_offset: int = -3,
) -> tuple[Project, Task]:
    from app.repositories.company_repository import CompanyRepository

    default_company = CompanyRepository(db_session).get_or_create_default()
    project = Project(
        company_id=default_company.id,
        name="Reminder Project",
        description="Testing overdue email reminders",
    )
    db_session.add(project)
    db_session.flush()

    task = Task(
        project_id=project.id,
        assigned_to=assigned_to,
        title="Submit quarterly report",
        description="Needs sign-off",
        status=status,
        priority=TaskPriority.HIGH,
        due_date=get_today_ist() + timedelta(days=days_offset),
    )
    db_session.add(task)
    db_session.commit()
    db_session.refresh(task)
    return project, task


def test_reminder_requires_login(client: TestClient) -> None:
    resp = client.post("/api/tasks/1/remind")
    assert resp.status_code == 401


def test_reminder_missing_task_returns_404(auth_client: TestClient) -> None:
    resp = auth_client.post("/api/tasks/9999/remind")
    assert resp.status_code == 404


def test_reminder_rejects_non_overdue_and_unassigned_tasks(
    auth_client: TestClient,
    test_user: Employee,
    db_session: Session,
) -> None:
    _p1, future_task = _create_overdue_task(db_session, assigned_to=test_user.id, days_offset=2)
    _p2, done_task = _create_overdue_task(
        db_session,
        assigned_to=test_user.id,
        status=TaskStatus.COMPLETED,
        days_offset=-2,
    )
    _p3, unassigned_task = _create_overdue_task(db_session, assigned_to=None, days_offset=-2)

    assert auth_client.post(f"/api/tasks/{future_task.id}/remind").status_code == 422
    assert auth_client.post(f"/api/tasks/{done_task.id}/remind").status_code == 422

    unassigned_resp = auth_client.post(f"/api/tasks/{unassigned_task.id}/remind")
    assert unassigned_resp.status_code == 422
    assert "unassigned" in unassigned_resp.json()["detail"].lower()


def test_reminder_returns_503_when_smtp_not_configured(
    auth_client: TestClient,
    test_user: Employee,
    db_session: Session,
    monkeypatch,
) -> None:
    monkeypatch.setenv("SMTP_USER", "")
    monkeypatch.setenv("SMTP_PASSWORD", "")
    get_settings.cache_clear()
    try:
        _project, task = _create_overdue_task(db_session, assigned_to=test_user.id)
        resp = auth_client.post(f"/api/tasks/{task.id}/remind")
        assert resp.status_code == 503
        assert "not configured" in resp.json()["detail"].lower()
    finally:
        get_settings.cache_clear()


def test_reminder_sends_email_to_db_recipient_using_starttls(
    auth_client: TestClient,
    test_user: Employee,
    db_session: Session,
    monkeypatch,
) -> None:
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USER", "sender@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "fake-app-password")
    get_settings.cache_clear()
    FakeSMTP.should_fail = False
    FakeSMTP.last_instance = None
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)

    try:
        project, task = _create_overdue_task(db_session, assigned_to=test_user.id)
        # Even if caller tries to pass another email, the DB assignee email must be used.
        resp = auth_client.post(
            f"/api/tasks/{task.id}/remind",
            json={"email": "attacker@example.com"},
        )
        assert resp.status_code == 200
        assert resp.json() == {"detail": f"Reminder email sent to {test_user.name}."}

        smtp = FakeSMTP.last_instance
        assert smtp is not None
        assert smtp.host == "smtp.gmail.com"
        assert smtp.port == 587
        assert smtp.starttls_called is True
        assert smtp.login_args == ("sender@example.com", "fake-app-password")
        assert len(smtp.sent_messages) == 1

        msg = smtp.sent_messages[0]
        assert msg["To"] == test_user.email
        assert msg["From"] == "sender@example.com"
        assert task.title in msg["Subject"]

        body = msg.get_content()
        assert task.title in body
        assert project.name in body
        assert task.due_date.isoformat() in body
    finally:
        get_settings.cache_clear()


def test_reminder_returns_502_on_smtp_error_without_leaking_password(
    auth_client: TestClient,
    test_user: Employee,
    db_session: Session,
    monkeypatch,
) -> None:
    secret_pw = "super-secret-smtp-password"
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USER", "sender@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", secret_pw)
    get_settings.cache_clear()
    FakeSMTP.should_fail = True
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)

    try:
        _project, task = _create_overdue_task(db_session, assigned_to=test_user.id)
        resp = auth_client.post(f"/api/tasks/{task.id}/remind")
        assert resp.status_code == 502
        detail = resp.json()["detail"]
        assert "smtp" in detail.lower()
        assert secret_pw not in detail
    finally:
        FakeSMTP.should_fail = False
        get_settings.cache_clear()
