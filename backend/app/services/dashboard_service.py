from sqlalchemy.orm import Session

from app.core.dates import get_today_ist
from app.models.enums import TaskStatus
from app.repositories.dashboard_repository import DashboardRepository
from app.schemas.dashboard import DashboardResponse, EmployeeTaskCount, StatusCounts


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
