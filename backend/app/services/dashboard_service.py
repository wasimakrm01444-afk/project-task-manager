from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.core.dates import calculate_is_overdue, get_today_ist
from app.models.enums import TaskStatus
from app.repositories.dashboard_repository import DashboardRepository
from app.schemas.dashboard import (
    DashboardResponse,
    EmployeeDashboardResponse,
    EmployeeTaskCount,
    MyTaskItem,
    StatusCounts,
)


class DashboardService:
    def __init__(self, db: Session) -> None:
        self.repo = DashboardRepository(db)

    def get_summary(self) -> DashboardResponse:
        today = get_today_ist()
        by_status = self.repo.count_tasks_by_status()

        employee_counts = [
            EmployeeTaskCount(employee_id=emp_id, name=name, task_count=count)
            for emp_id, name, count in self.repo.count_tasks_per_employee()
        ]
        employee_counts.append(
            EmployeeTaskCount(
                employee_id=None,
                name="Unassigned",
                task_count=self.repo.count_unassigned_tasks(),
            )
        )

        return DashboardResponse(
            total_projects=self.repo.count_projects(),
            total_tasks=self.repo.count_tasks(),
            status_counts=StatusCounts(
                todo=by_status.get(TaskStatus.TODO, 0),
                in_progress=by_status.get(TaskStatus.IN_PROGRESS, 0),
                completed=by_status.get(TaskStatus.COMPLETED, 0),
            ),
            overdue_tasks=self.repo.count_overdue_tasks(today),
            tasks_per_employee=employee_counts,
        )

    def get_my_dashboard(self, employee_id: int) -> EmployeeDashboardResponse:
        """Build a personal dashboard using only the logged-in user's ID."""
        today = get_today_ist()
        due_soon_end = today + timedelta(days=2)
        rows = self.repo.list_employee_tasks(employee_id)

        todo = 0
        in_progress = 0
        completed = 0
        overdue = 0
        due_soon = 0
        items: list[MyTaskItem] = []

        for task, project_name in rows:
            is_overdue = calculate_is_overdue(task.due_date, task.status, today=today)
            is_due_soon = bool(
                task.due_date is not None
                and task.status != TaskStatus.COMPLETED
                and today <= task.due_date <= due_soon_end
            )

            if task.status == TaskStatus.COMPLETED:
                completed += 1
            elif task.status == TaskStatus.IN_PROGRESS:
                in_progress += 1
            else:
                todo += 1

            if is_overdue:
                overdue += 1
            if is_due_soon:
                due_soon += 1

            items.append(
                MyTaskItem(
                    id=task.id,
                    project_id=task.project_id,
                    project_name=project_name,
                    title=task.title,
                    status=task.status.value,
                    priority=task.priority.value,
                    due_date=task.due_date,
                    is_overdue=is_overdue,
                    is_due_soon=is_due_soon,
                )
            )

        # Overdue tasks first, then earliest due date, then undated tasks last.
        items.sort(
            key=lambda item: (
                0 if item.is_overdue else 1,
                0 if item.due_date is not None else 1,
                item.due_date or date.max,
                item.id,
            )
        )

        return EmployeeDashboardResponse(
            total_tasks=len(items),
            status_counts=StatusCounts(
                todo=todo,
                in_progress=in_progress,
                completed=completed,
            ),
            overdue_tasks=overdue,
            due_soon_tasks=due_soon,
            tasks=items,
        )
