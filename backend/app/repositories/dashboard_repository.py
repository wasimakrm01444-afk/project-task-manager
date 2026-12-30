from datetime import date

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.models.enums import TaskStatus
from app.models.project import Project
from app.models.task import Task


class DashboardRepository:
    """Aggregate queries used to build admin and employee dashboards."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def count_projects(self, company_id: int | None = None) -> int:
        stmt = select(func.count(Project.id)).where(Project.archived_at.is_(None))
        if company_id is not None:
            stmt = stmt.where(Project.company_id == company_id)
        return int(self.db.scalar(stmt) or 0)

    def count_tasks(self, company_id: int | None = None) -> int:
        stmt = (
            select(func.count(Task.id))
            .join(Project, Project.id == Task.project_id)
            .where(Project.archived_at.is_(None))
        )
        if company_id is not None:
            stmt = stmt.where(Project.company_id == company_id)
        return int(self.db.scalar(stmt) or 0)

    def count_tasks_by_status(self, company_id: int | None = None) -> dict[TaskStatus, int]:
        stmt = (
            select(Task.status, func.count(Task.id))
            .join(Project, Project.id == Task.project_id)
            .where(Project.archived_at.is_(None))
            .group_by(Task.status)
        )
        if company_id is not None:
            stmt = stmt.where(Project.company_id == company_id)
        rows = self.db.execute(stmt).all()
        return {status: int(count) for status, count in rows}

    def count_overdue_tasks(self, today: date, company_id: int | None = None) -> int:
        stmt = (
            select(func.count(Task.id))
            .join(Project, Project.id == Task.project_id)
            .where(
                Project.archived_at.is_(None),
                Task.due_date.is_not(None),
                Task.due_date < today,
                Task.status != TaskStatus.COMPLETED,
            )
        )
        if company_id is not None:
            stmt = stmt.where(Project.company_id == company_id)
        return int(self.db.scalar(stmt) or 0)

    def count_tasks_per_employee(self, company_id: int | None = None) -> list[tuple[int, str, int]]:
        active_task_id = case((Project.archived_at.is_(None), Task.id), else_=None)
        stmt = (
            select(Employee.id, Employee.name, func.count(active_task_id))
            .outerjoin(Task, Task.assigned_to == Employee.id)
            .outerjoin(Project, Project.id == Task.project_id)
            .where(Employee.is_admin.is_(False))
            .group_by(Employee.id, Employee.name)
            .order_by(Employee.id.asc())
        )
        if company_id is not None:
            stmt = stmt.where(Employee.company_id == company_id)
        return [(emp_id, name, int(count)) for emp_id, name, count in self.db.execute(stmt).all()]

    def count_unassigned_tasks(self, company_id: int | None = None) -> int:
        stmt = (
            select(func.count(Task.id))
            .join(Project, Project.id == Task.project_id)
            .where(Project.archived_at.is_(None), Task.assigned_to.is_(None))
        )
        if company_id is not None:
            stmt = stmt.where(Project.company_id == company_id)
        return int(self.db.scalar(stmt) or 0)

    def list_employee_tasks(self, employee_id: int) -> list[tuple[Task, str]]:
        stmt = (
            select(Task, Project.name)
            .join(Project, Project.id == Task.project_id)
            .where(Project.archived_at.is_(None), Task.assigned_to == employee_id)
            .order_by(Task.id.asc())
        )
        return [(task, project_name) for task, project_name in self.db.execute(stmt).all()]
