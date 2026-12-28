from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.models.enums import TaskStatus
from app.models.project import Project
from app.models.task import Task


class DashboardRepository:
    """Aggregate queries used to build admin and employee dashboards."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def count_projects(self) -> int:
        return int(self.db.scalar(select(func.count(Project.id))) or 0)

    def count_tasks(self) -> int:
        return int(self.db.scalar(select(func.count(Task.id))) or 0)

    def count_tasks_by_status(self) -> dict[TaskStatus, int]:
        rows = self.db.execute(
            select(Task.status, func.count(Task.id)).group_by(Task.status)
        ).all()
        return {status: int(count) for status, count in rows}

    def count_overdue_tasks(self, today: date) -> int:
        stmt = select(func.count(Task.id)).where(
            Task.due_date.is_not(None),
            Task.due_date < today,
            Task.status != TaskStatus.COMPLETED,
        )
        return int(self.db.scalar(stmt) or 0)

    def count_tasks_per_employee(self) -> list[tuple[int, str, int]]:
        stmt = (
            select(Employee.id, Employee.name, func.count(Task.id))
            .outerjoin(Task, Task.assigned_to == Employee.id)
            .where(Employee.is_admin.is_(False))
            .group_by(Employee.id, Employee.name)
            .order_by(Employee.id.asc())
        )
        return [(emp_id, name, int(count)) for emp_id, name, count in self.db.execute(stmt).all()]

    def count_unassigned_tasks(self) -> int:
        stmt = select(func.count(Task.id)).where(Task.assigned_to.is_(None))
        return int(self.db.scalar(stmt) or 0)

    def list_employee_tasks(self, employee_id: int) -> list[tuple[Task, str]]:
        stmt = (
            select(Task, Project.name)
            .join(Project, Project.id == Task.project_id)
            .where(Task.assigned_to == employee_id)
            .order_by(Task.id.asc())
        )
        return [(task, project_name) for task, project_name in self.db.execute(stmt).all()]
