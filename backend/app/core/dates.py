from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.core.config import get_settings
from app.models.enums import TaskStatus


def get_today_ist() -> date:
    """Return today's date in the configured timezone (Asia/Kolkata)."""
    tz = ZoneInfo(get_settings().timezone)
    return datetime.now(tz).date()


def calculate_is_overdue(
    due_date: date | None,
    status: TaskStatus,
    today: date | None = None,
) -> bool:
    """Overdue means due before today (IST) and not Completed."""
    if due_date is None or status == TaskStatus.COMPLETED:
        return False
    reference_day = today if today is not None else get_today_ist()
    # A task due today is not overdue yet.
    return due_date < reference_day
