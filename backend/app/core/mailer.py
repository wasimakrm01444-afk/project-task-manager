from datetime import date
from email.message import EmailMessage
import smtplib

from app.core.config import get_settings
from app.core.exceptions import EmailDeliveryError, ServiceUnavailableError


def _send_email(*, recipient_email: str, subject: str, body: str) -> None:
    """Send a plain-text email via SMTP with STARTTLS."""
    settings = get_settings()
    if not settings.is_smtp_configured():
        raise ServiceUnavailableError(
            "Email reminders are not configured. Set SMTP_HOST, SMTP_PORT, SMTP_USER, and SMTP_PASSWORD in .env."
        )

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_user.strip()
    message["To"] = recipient_email
    message.set_content(body)

    try:
        with smtplib.SMTP(settings.smtp_host.strip(), settings.smtp_port, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(settings.smtp_user.strip(), settings.smtp_password)
            server.send_message(message)
    except (smtplib.SMTPException, OSError) as exc:
        # Never expose SMTP credentials or low-level auth details to API callers.
        raise EmailDeliveryError(
            "Could not send reminder email. Check your SMTP settings and try again."
        ) from exc


def send_task_reminder_email(
    *,
    recipient_email: str,
    recipient_name: str,
    task_title: str,
    project_name: str,
    due_date: date,
) -> None:
    """Send an overdue task reminder email."""
    body = (
        f"Hello {recipient_name},\n\n"
        f"This is a reminder that the following task is overdue:\n\n"
        f"Task: {task_title}\n"
        f"Project: {project_name}\n"
        f"Due date: {due_date.isoformat()}\n\n"
        f"Please update the task status in Project & Task Manager.\n"
    )
    _send_email(
        recipient_email=recipient_email,
        subject=f"Overdue Task Reminder: {task_title}",
        body=body,
    )


def _format_task_lines(items: list[tuple[str, str, date]]) -> str:
    return "\n".join(
        f"- {title} (Project: {project_name}, Due: {due_date.isoformat()})"
        for title, project_name, due_date in items
    )


def send_employee_alert_email(
    *,
    recipient_email: str,
    recipient_name: str,
    custom_message: str,
    overdue_tasks: list[tuple[str, str, date]],
    due_soon_tasks: list[tuple[str, str, date]],
) -> None:
    """Send a task alert email with a custom message and task lists."""
    sections = [
        f"Hello {recipient_name},",
        custom_message,
    ]

    if overdue_tasks:
        sections.append("Overdue tasks:\n" + _format_task_lines(overdue_tasks))
    if due_soon_tasks:
        sections.append("Due within 2 days:\n" + _format_task_lines(due_soon_tasks))

    sections.append("Please review these tasks in Project & Task Manager.")
    _send_email(
        recipient_email=recipient_email,
        subject="Task Alert: Overdue and Due-Soon Tasks",
        body="\n\n".join(sections) + "\n",
    )
