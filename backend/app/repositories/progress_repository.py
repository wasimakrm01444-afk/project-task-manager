from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.models.task import Task


class ProgressRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_employees(self) -> list[tuple[int, str]]:
        rows = self.db.execute(
            select(Employee.id, Employee.name)
            .where(Employee.is_admin.is_(False))
            .order_by(Employee.id.asc())
        ).all()
        return [(emp_id, name) for emp_id, name in rows]

    def list_tasks_for_progress(self) -> list[Task]:
        return list(self.db.scalars(select(Task)).all())
