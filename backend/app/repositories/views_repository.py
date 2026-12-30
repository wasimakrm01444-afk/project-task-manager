from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.models.enums import TaskStatus
from app.models.project import Project
from app.models.task import Task


class ViewsRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_employees(self, company_id: int | None = None) -> list[Employee]:
        stmt = (
            select(Employee)
            .where(Employee.is_admin.is_(False))
            .order_by(Employee.name.asc(), Employee.id.asc())
        )
        if company_id is not None:
            stmt = stmt.where(Employee.company_id == company_id)
        return list(self.db.scalars(stmt).all())

    def list_open_tasks(self, company_id: int | None = None) -> list[tuple[Task, str]]:
        stmt = (
            select(Task, Project.name)
            .join(Project, Project.id == Task.project_id)
            .where(
                Project.archived_at.is_(None),
                Task.status != TaskStatus.COMPLETED,
            )
            .order_by(Task.due_date.asc().nulls_last(), Task.id.asc())
        )
        if company_id is not None:
            stmt = stmt.where(Project.company_id == company_id)
        return [(t, pname) for t, pname in self.db.execute(stmt).all()]

    def list_calendar_tasks(
        self,
        start_date: date,
        end_date: date,
        *,
        company_id: int | None = None,
        assigned_to: int | None = None,
    ) -> list[tuple[Task, str, str | None]]:
        stmt = (
            select(Task, Project.name, Employee.name)
            .join(Project, Project.id == Task.project_id)
            .outerjoin(Employee, Employee.id == Task.assigned_to)
            .where(
                Project.archived_at.is_(None),
                Task.due_date.is_not(None),
                Task.due_date >= start_date,
                Task.due_date <= end_date,
            )
            .order_by(Task.due_date.asc(), Task.id.asc())
        )
        if company_id is not None:
            stmt = stmt.where(Project.company_id == company_id)
        if assigned_to is not None:
            stmt = stmt.where(Task.assigned_to == assigned_to)
        return [(t, pname, ename) for t, pname, ename in self.db.execute(stmt).all()]
