from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.repositories.base import BaseRepository


class EmployeeRepository(BaseRepository[Employee]):
    def __init__(self, db: Session) -> None:
        super().__init__(db, Employee)

    def get_by_email(self, email: str) -> Employee | None:
        stmt = select(Employee).where(func.lower(Employee.email) == email.lower())
        return self.db.scalar(stmt)

    def get_by_username(self, username: str) -> Employee | None:
        stmt = select(Employee).where(func.lower(Employee.username) == username.lower())
        return self.db.scalar(stmt)

    def list_all(self) -> list[Employee]:
        stmt = select(Employee).order_by(Employee.id.asc())
        return list(self.db.scalars(stmt).all())
