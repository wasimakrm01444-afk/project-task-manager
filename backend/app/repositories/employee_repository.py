from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.employee import Employee
from app.models.enums import TaskStatus
from app.models.project import Project
from app.models.task import Task
from app.repositories.base import BaseRepository


class EmployeeRepository(BaseRepository[Employee]):
    def __init__(self, db: Session) -> None:
        super().__init__(db, Employee)

    def get_by_id(self, entity_id: int) -> Employee | None:
        stmt = (
            select(Employee)
            .options(joinedload(Employee.company))
            .where(Employee.id == entity_id)
        )
        return self.db.scalar(stmt)

    def get_by_email(self, email: str) -> Employee | None:
        stmt = (
            select(Employee)
            .options(joinedload(Employee.company))
            .where(func.lower(Employee.email) == email.lower())
        )
        return self.db.scalar(stmt)

    def get_by_username(self, username: str) -> Employee | None:
        stmt = (
            select(Employee)
            .options(joinedload(Employee.company))
            .where(func.lower(Employee.username) == username.lower())
        )
        return self.db.scalar(stmt)

    def list_all(self) -> list[Employee]:
        stmt = select(Employee).options(joinedload(Employee.company)).order_by(Employee.id.asc())
        return list(self.db.scalars(stmt).all())

    def list_non_admin(self, company_id: int | None = None) -> list[Employee]:
        stmt = (
            select(Employee)
            .options(joinedload(Employee.company))
            .where(Employee.is_admin.is_(False))
            .order_by(Employee.id.asc())
        )
        if company_id is not None:
            stmt = stmt.where(Employee.company_id == company_id)
        return list(self.db.scalars(stmt).all())

    def list_admins_in_company(self, company_id: int) -> list[Employee]:
        """Return all admin accounts belonging to the given company."""
        stmt = (
            select(Employee)
            .where(
                Employee.company_id == company_id,
                Employee.is_admin.is_(True),
            )
            .order_by(Employee.id.asc())
        )
        return list(self.db.scalars(stmt).all())

    def list_by_usernames_in_company(
        self,
        company_id: int,
        usernames: list[str],
    ) -> list[Employee]:
        if not usernames:
            return []
        lowered = [u.lower() for u in usernames]
        stmt = select(Employee).where(
            Employee.company_id == company_id,
            func.lower(Employee.username).in_(lowered),
        )
        return list(self.db.scalars(stmt).all())

    def update_password(
        self,
        employee: Employee,
        *,
        password_hash: str,
        must_change_password: bool,
    ) -> Employee:
        """Replace password hash, update reset flag, and invalidate older sessions."""
        employee.password_hash = password_hash
        employee.must_change_password = must_change_password
        employee.token_version += 1
        return employee

    def get_alert_counts(
        self,
        today: date,
        company_id: int | None = None,
    ) -> dict[int, tuple[int, int]]:
        """Return {employee_id: (overdue_count, due_soon_count)} for non-Completed tasks."""
        due_soon_end = today + timedelta(days=2)
        stmt = (
            select(Task.assigned_to, Task.due_date)
            .join(Project, Project.id == Task.project_id)
            .where(
                Project.archived_at.is_(None),
                Task.assigned_to.is_not(None),
                Task.due_date.is_not(None),
                Task.status != TaskStatus.COMPLETED,
                Task.due_date <= due_soon_end,
            )
        )
        if company_id is not None:
            stmt = stmt.where(Project.company_id == company_id)
        counts: dict[int, list[int]] = {}
        for emp_id, due_date in self.db.execute(stmt).all():
            bucket = counts.setdefault(emp_id, [0, 0])
            if due_date < today:
                bucket[0] += 1
            elif due_date <= due_soon_end:
                bucket[1] += 1
        return {emp_id: (pair[0], pair[1]) for emp_id, pair in counts.items()}

    def list_alert_tasks(
        self,
        employee_id: int,
        today: date,
    ) -> tuple[list[tuple[str, str, date]], list[tuple[str, str, date]]]:
        """Return (overdue_tasks, due_soon_tasks) as (title, project_name, due_date)."""
        due_soon_end = today + timedelta(days=2)
        stmt = (
            select(Task.title, Project.name, Task.due_date)
            .join(Project, Project.id == Task.project_id)
            .where(
                Project.archived_at.is_(None),
                Task.assigned_to == employee_id,
                Task.due_date.is_not(None),
                Task.status != TaskStatus.COMPLETED,
                Task.due_date <= due_soon_end,
            )
            .order_by(Task.due_date.asc(), Task.id.asc())
        )
        overdue: list[tuple[str, str, date]] = []
        due_soon: list[tuple[str, str, date]] = []
        for title, project_name, due_date in self.db.execute(stmt).all():
            if due_date < today:
                overdue.append((title, project_name, due_date))
            else:
                due_soon.append((title, project_name, due_date))
        return overdue, due_soon
