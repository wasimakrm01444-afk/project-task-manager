from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.core.security import hash_password
from app.models.employee import Employee
from app.repositories.employee_repository import EmployeeRepository
from app.schemas.employee import EmployeeCreate


class EmployeeService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = EmployeeRepository(db)

    def list_employees(self) -> list[Employee]:
        return self.repo.list_all()

    def get_employee(self, employee_id: int) -> Employee:
        employee = self.repo.get_by_id(employee_id)
        if employee is None:
            raise NotFoundError(f"Employee with id {employee_id} not found.")
        return employee

    def create_employee(self, data: EmployeeCreate) -> Employee:
        normalized_email = str(data.email).strip().lower()
        normalized_username = data.username.strip().lower()

        if self.repo.get_by_username(normalized_username) is not None:
            raise ConflictError("An employee with this username already exists.")
        if self.repo.get_by_email(normalized_email) is not None:
            raise ConflictError("An employee with this email already exists.")

        employee = Employee(
            name=data.name,
            username=normalized_username,
            email=normalized_email,
            role=data.role,
            password_hash=hash_password(data.password),
        )
        try:
            self.repo.add(employee)
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("An employee with this username or email already exists.") from exc

        self.db.refresh(employee)
        return employee
