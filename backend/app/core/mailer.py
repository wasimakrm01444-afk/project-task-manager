from datetime import date
from email.message import EmailMessage
import smtplib

from app.core.config import get_settings
from app.core.exceptions import EmailDeliveryError, ServiceUnavailableError


def send_task_reminder_email(
    *,
    recipient_email: str,
    recipient_name: str,
    task_title: str,
    project_name: str,
    due_date: date,
) -> None:
    """Send an overdue task reminder email via SMTP with STARTTLS."""
    settings = get_settings()
    if not settings.is_smtp_configured():
        raise ServiceUnavailableError(
            "Email reminders are not configured. Set SMTP_HOST, SMTP_PORT, SMTP_USER, and SMTP_PASSWORD in .env."
        )

    message = EmailMessage()
    message["Subject"] = f"Overdue Task Reminder: {task_title}"
    message["From"] = settings.smtp_user.strip()
    message["To"] = recipient_email
    message.set_content(
        f"Hello {recipient_name},\n\n"
        f"This is a reminder that the following task is overdue:\n\n"
        f"Task: {task_title}\n"
        f"Project: {project_name}\n"
        f"Due date: {due_date.isoformat()}\n\n"
        f"Please update the task status in Project & Task Manager.\n"
    )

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
