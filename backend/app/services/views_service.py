import calendar
import re
from datetime import date

from sqlalchemy.orm import Session

from app.core.dates import calculate_is_overdue, get_today_ist
from app.core.exceptions import BusinessValidationError
from app.core.permissions import resolve_company_scope
from app.models.employee import Employee
from app.repositories.views_repository import ViewsRepository
from app.schemas.views import (
    CalendarResponse,
    CalendarTaskItem,
    WorkloadLane,
    WorkloadResponse,
    WorkloadTaskItem,
)

MONTH_RE = re.compile(r"^(\d{4})-(\d{2})$")


class ViewsService:
    def __init__(self, db: Session) -> None:
        self.repo = ViewsRepository(db)

    def get_workload(
        self,
        current_user: Employee,
        *,
        company_id: int | None = None,
    ) -> WorkloadResponse:
        scoped_company_id = resolve_company_scope(current_user, company_id)
        today = get_today_ist()
        employees = self.repo.list_employees(company_id=scoped_company_id)
        open_tasks = self.repo.list_open_tasks(company_id=scoped_company_id)

        lane_map: dict[int | None, WorkloadLane] = {
            emp.id: WorkloadLane(
                employee_id=emp.id,
                name=emp.name,
                role=emp.role,
                tasks=[],
            )
            for emp in employees
        }
        unassigned_lane = WorkloadLane(
            employee_id=None,
            name="Unassigned",
            role="Open queue",
            tasks=[],
        )
        lane_map[None] = unassigned_lane

        for task, project_name in open_tasks:
            key = task.assigned_to if task.assigned_to in lane_map else None
            lane_map[key].tasks.append(
                WorkloadTaskItem(
                    id=task.id,
                    project_id=task.project_id,
                    project_name=project_name,
                    title=task.title,
                    status=task.status.value,
                    priority=task.priority.value,
                    due_date=task.due_date,
                    is_overdue=calculate_is_overdue(task.due_date, task.status, today=today),
                )
            )

        lanes = [unassigned_lane] + [lane_map[emp.id] for emp in employees]
        return WorkloadResponse(lanes=lanes)

    def get_calendar(
        self,
        current_user: Employee,
        *,
        month: str | None = None,
        company_id: int | None = None,
    ) -> CalendarResponse:
        today = get_today_ist()
        effective_month = month.strip() if month else f"{today.year:04d}-{today.month:02d}"
        match = MONTH_RE.match(effective_month)
        if not match:
            raise BusinessValidationError("Month must be in YYYY-MM format.")

        year = int(match.group(1))
        month_num = int(match.group(2))
        if not (1 <= month_num <= 12):
            raise BusinessValidationError("Month must be between 01 and 12.")

        last_day = calendar.monthrange(year, month_num)[1]
        start_date = date(year, month_num, 1)
        end_date = date(year, month_num, last_day)

        scoped_company_id = resolve_company_scope(current_user, company_id)
        assigned_to = None if current_user.is_admin else current_user.id

        rows = self.repo.list_calendar_tasks(
            start_date,
            end_date,
            company_id=scoped_company_id,
            assigned_to=assigned_to,
        )
        return CalendarResponse(
            month=effective_month,
            tasks=[
                CalendarTaskItem(
                    id=task.id,
                    project_id=task.project_id,
                    project_name=project_name,
                    title=task.title,
                    status=task.status.value,
                    priority=task.priority.value,
                    assignee_name=assignee_name,
                    due_date=task.due_date,
                    is_overdue=calculate_is_overdue(task.due_date, task.status, today=today),
                )
                for task, project_name, assignee_name in rows
                if task.due_date is not None
            ],
        )
