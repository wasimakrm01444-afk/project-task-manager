import calendar
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.dates import calculate_is_overdue
from app.core.permissions import resolve_company_scope
from app.models.employee import Employee
from app.models.enums import TaskStatus
from app.repositories.progress_repository import ProgressRepository
from app.schemas.dashboard import StatusCounts
from app.schemas.progress import EmployeeProgress, ProgressBucket, ProgressResponse


def _shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    total = year * 12 + (month - 1) + delta
    return total // 12, (total % 12) + 1


def _to_local_date(value: datetime | None, tz: ZoneInfo) -> date | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.date()
    return value.astimezone(tz).date()


class ProgressService:
    def __init__(self, db: Session) -> None:
        self.repo = ProgressRepository(db)

    def get_progress(
        self,
        current_user: Employee | None = None,
        company_id: int | None = None,
    ) -> ProgressResponse:
        scoped_company_id = (
            resolve_company_scope(current_user, company_id)
            if current_user is not None
            else company_id
        )
        tz = ZoneInfo(get_settings().timezone)
        today = datetime.now(tz).date()

        employees = self.repo.list_employees(company_id=scoped_company_id)
        tasks = self.repo.list_tasks_for_progress(company_id=scoped_company_id)

        # Build the last 8 Monday-Sunday weeks (oldest to newest) in Asia/Kolkata.
        current_week_start = today - timedelta(days=today.weekday())
        week_starts = [current_week_start - timedelta(weeks=offset) for offset in range(7, -1, -1)]
        weekly_map: dict[date, ProgressBucket] = {}
        for start in week_starts:
            end = start + timedelta(days=6)
            weekly_map[start] = ProgressBucket(
                label=start.strftime("%d %b"),
                period_start=start.isoformat(),
                period_end=end.isoformat(),
                created=0,
                completed=0,
            )

        # Build the last 6 calendar months (oldest to newest) in Asia/Kolkata.
        month_keys = [_shift_month(today.year, today.month, -offset) for offset in range(5, -1, -1)]
        monthly_map: dict[tuple[int, int], ProgressBucket] = {}
        for year, month in month_keys:
            last_day = calendar.monthrange(year, month)[1]
            start = date(year, month, 1)
            end = date(year, month, last_day)
            monthly_map[(year, month)] = ProgressBucket(
                label=start.strftime("%b %Y"),
                period_start=start.isoformat(),
                period_end=end.isoformat(),
                created=0,
                completed=0,
            )

        # Build per-person counters (including zero-task employees + Unassigned).
        per_person: dict[int | None, EmployeeProgress] = {
            emp_id: EmployeeProgress(
                employee_id=emp_id,
                name=name,
                total=0,
                completed=0,
                review=0,
                in_progress=0,
                todo=0,
                overdue=0,
            )
            for emp_id, name in employees
        }
        per_person[None] = EmployeeProgress(
            employee_id=None,
            name="Unassigned",
            total=0,
            completed=0,
            review=0,
            in_progress=0,
            todo=0,
            overdue=0,
        )

        todo_total = 0
        in_progress_total = 0
        review_total = 0
        completed_total = 0

        for task in tasks:
            created_day = _to_local_date(task.created_at, tz)
            if created_day is not None:
                c_week = created_day - timedelta(days=created_day.weekday())
                if c_week in weekly_map:
                    weekly_map[c_week].created += 1
                c_month = (created_day.year, created_day.month)
                if c_month in monthly_map:
                    monthly_map[c_month].created += 1

            completed_day = _to_local_date(task.completed_at, tz)
            if completed_day is not None:
                d_week = completed_day - timedelta(days=completed_day.weekday())
                if d_week in weekly_map:
                    weekly_map[d_week].completed += 1
                d_month = (completed_day.year, completed_day.month)
                if d_month in monthly_map:
                    monthly_map[d_month].completed += 1

            person_key = task.assigned_to if task.assigned_to in per_person else None
            row = per_person[person_key]
            row.total += 1
            if task.status == TaskStatus.COMPLETED:
                row.completed += 1
                completed_total += 1
            elif task.status == TaskStatus.REVIEW:
                row.review += 1
                review_total += 1
            elif task.status == TaskStatus.IN_PROGRESS:
                row.in_progress += 1
                in_progress_total += 1
            else:
                row.todo += 1
                todo_total += 1

            if calculate_is_overdue(task.due_date, task.status, today=today):
                row.overdue += 1

        employee_list = [per_person[emp_id] for emp_id, _name in employees]
        employee_list.append(per_person[None])

        return ProgressResponse(
            weekly=[weekly_map[start] for start in week_starts],
            monthly=[monthly_map[key] for key in month_keys],
            status_counts=StatusCounts(
                todo=todo_total,
                in_progress=in_progress_total,
                review=review_total,
                completed=completed_total,
            ),
            per_employee=employee_list,
        )
