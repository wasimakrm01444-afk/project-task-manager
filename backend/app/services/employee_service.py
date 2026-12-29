import secrets

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dates import get_today_ist
from app.core.exceptions import BusinessValidationError, ConflictError, NotFoundError
from app.core.mailer import send_employee_alert_email
from app.core.security import hash_password
from app.models.employee import Employee
from app.repositories.employee_repository import EmployeeRepository
from app.schemas.employee import (
    EmployeeAlertRequest,
    EmployeeCreate,
    EmployeePasswordResetResponse,
    EmployeeResponse,
    EmployeeSummaryResponse,
)


class EmployeeService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = EmployeeRepository(db)

    def _to_response(
        self,
        employee: Employee,
        overdue_count: int = 0,
        due_soon_count: int = 0,
    ) -> EmployeeResponse:
        return EmployeeResponse(
            id=employee.id,
            name=employee.name,
            username=employee.username,
            email=employee.email,
            role=employee.role,
            is_admin=employee.is_admin,
            must_change_password=employee.must_change_password,
            overdue_count=overdue_count,
            due_soon_count=due_soon_count,
            created_at=employee.created_at,
        )

    def list_employees(self) -> list[EmployeeResponse]:
        """Full non-admin employee list for admins (admin accounts excluded)."""
        today = get_today_ist()
        alert_counts = self.repo.get_alert_counts(today)
        employees = self.repo.list_non_admin()
        return [
            self._to_response(emp, *alert_counts.get(emp.id, (0, 0)))
            for emp in employees
        ]

    def list_employee_summaries(self) -> list[EmployeeSummaryResponse]:
        """Restricted non-admin list (id, name, role only) for regular employees."""
        employees = self.repo.list_non_admin()
        return [
            EmployeeSummaryResponse(id=emp.id, name=emp.name, role=emp.role)
            for emp in employees
        ]

    def get_employee(self, employee_id: int) -> EmployeeResponse:
        employee = self.repo.get_by_id(employee_id)
        if employee is None:
            raise NotFoundError(f"Employee with id {employee_id} not found.")
        today = get_today_ist()
        alert_counts = self.repo.get_alert_counts(today)
        return self._to_response(employee, *alert_counts.get(employee.id, (0, 0)))

    def create_employee(self, data: EmployeeCreate) -> EmployeeResponse:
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
            is_admin=False,  # Always false; no API can create an admin.
            password_hash=hash_password(data.password),
        )
        try:
            self.repo.add(employee)
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("An employee with this username or email already exists.") from exc

        self.db.refresh(employee)
        return self._to_response(employee)

    def send_alert(self, employee_id: int, data: EmployeeAlertRequest) -> dict[str, str]:
        employee = self.repo.get_by_id(employee_id)
        if employee is None:
            raise NotFoundError(f"Employee with id {employee_id} not found.")

        if employee.is_admin:
            raise BusinessValidationError("Alerts cannot be sent to admin accounts.")

        today = get_today_ist()
        overdue_tasks, due_soon_tasks = self.repo.list_alert_tasks(employee.id, today)
        if not overdue_tasks and not due_soon_tasks:
            raise BusinessValidationError(
                "This employee has no overdue or due-soon tasks to alert about."
            )

        # Recipient email always comes from the database, never from the request.
        send_employee_alert_email(
            recipient_email=employee.email,
            recipient_name=employee.name,
            custom_message=data.message,
            overdue_tasks=overdue_tasks,
            due_soon_tasks=due_soon_tasks,
        )
        return {"detail": f"Alert email sent to {employee.name}."}

    def reset_password(
        self,
        employee_id: int,
        current_admin: Employee,
    ) -> EmployeePasswordResetResponse:
        employee = self.repo.get_by_id(employee_id)
        if employee is None:
            raise NotFoundError(f"Employee with id {employee_id} not found.")

        if employee.id == current_admin.id:
            raise BusinessValidationError(
                "Use Change Password to update your own password."
            )

        # Generate a cryptographically random temporary password; never log or store it in plain text.
        temporary_password = secrets.token_urlsafe(12)
        self.repo.update_password(
            employee,
            password_hash=hash_password(temporary_password),
            must_change_password=True,
        )
        self.db.commit()
        self.db.refresh(employee)

        return EmployeePasswordResetResponse(
            employee_id=employee.id,
            username=employee.username,
            name=employee.name,
            temporary_password=temporary_password,
            detail="Temporary password generated. Copy it now; it will not be shown again.",
        )
