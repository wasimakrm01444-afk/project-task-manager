from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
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
        if self.repo.get_by_email(normalized_email) is not None:
            raise ConflictError("An employee with this email already exists.")

        employee = Employee(
            name=data.name,
            email=normalized_email,
            role=data.role,
        )
        try:
            self.repo.add(employee)
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("An employee with this email already exists.") from exc

        self.db.refresh(employee)
        return employee
