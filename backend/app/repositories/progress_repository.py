from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.models.project import Project
from app.models.task import Task


class ProgressRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_employees(self, company_id: int | None = None) -> list[tuple[int, str]]:
        stmt = (
            select(Employee.id, Employee.name)
            .where(Employee.is_admin.is_(False))
            .order_by(Employee.id.asc())
        )
        if company_id is not None:
            stmt = stmt.where(Employee.company_id == company_id)
        rows = self.db.execute(stmt).all()
        return [(emp_id, name) for emp_id, name in rows]

    def list_tasks_for_progress(self, company_id: int | None = None) -> list[Task]:
        stmt = (
            select(Task)
            .join(Project, Project.id == Task.project_id)
            .where(Project.archived_at.is_(None))
        )
        if company_id is not None:
            stmt = stmt.where(Project.company_id == company_id)
        return list(self.db.scalars(stmt).all())
