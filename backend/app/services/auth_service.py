from sqlalchemy.orm import Session

from app.core.exceptions import UnauthorizedError
from app.core.security import create_access_token, verify_password
from app.models.employee import Employee
from app.repositories.employee_repository import EmployeeRepository
from app.schemas.auth import LoginRequest


class AuthService:
    def __init__(self, db: Session) -> None:
        self.repo = EmployeeRepository(db)

    def login(self, data: LoginRequest) -> tuple[Employee, str]:
        employee = self.repo.get_by_username(data.username)
        if employee is None or not verify_password(data.password, employee.password_hash):
            # Use one generic message so callers cannot probe which usernames exist.
            raise UnauthorizedError("Invalid username or password.")

        token = create_access_token(employee.id, employee.username)
        return employee, token
