from sqlalchemy.orm import Session

from app.core.exceptions import BusinessValidationError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.employee import Employee
from app.repositories.employee_repository import EmployeeRepository
from app.schemas.auth import ChangePasswordRequest, LoginRequest


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = EmployeeRepository(db)

    def login(self, data: LoginRequest) -> tuple[Employee, str]:
        employee = self.repo.get_by_username(data.username)
        if employee is None or not verify_password(data.password, employee.password_hash):
            # Use one generic message so callers cannot probe which usernames exist.
            raise UnauthorizedError("Invalid username or password.")

        token = create_access_token(employee.id, employee.username, employee.token_version)
        return employee, token

    def change_password(
        self,
        employee: Employee,
        data: ChangePasswordRequest,
    ) -> tuple[Employee, str]:
        if not verify_password(data.current_password, employee.password_hash):
            raise BusinessValidationError("Current password is incorrect.")

        self.repo.update_password(
            employee,
            password_hash=hash_password(data.new_password),
            must_change_password=False,
        )
        self.db.commit()
        self.db.refresh(employee)

        # Issue a fresh token for the current browser; older tokens now fail version check.
        token = create_access_token(employee.id, employee.username, employee.token_version)
        return employee, token
