import secrets

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dates import get_today_ist
from app.core.exceptions import (
    BusinessValidationError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)
from app.core.mailer import send_employee_alert_email
from app.core.permissions import can_access_employee, resolve_company_scope
from app.core.security import hash_password
from app.models.employee import Employee
from app.repositories.company_repository import CompanyRepository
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
        self.company_repo = CompanyRepository(db)

    def _to_response(
        self,
        employee: Employee,
        overdue_count: int = 0,
        due_soon_count: int = 0,
    ) -> EmployeeResponse:
        return EmployeeResponse(
            id=employee.id,
            company_id=employee.company_id,
            company_name=employee.company_name,
            name=employee.name,
            username=employee.username,
            email=employee.email,
            role=employee.role,
            is_admin=employee.is_admin,
            is_super_admin=employee.is_super_admin,
            must_change_password=employee.must_change_password,
            overdue_count=overdue_count,
            due_soon_count=due_soon_count,
            created_at=employee.created_at,
        )

    def _get_scoped_employee(self, employee_id: int, current_user: Employee) -> Employee:
        employee = self.repo.get_by_id(employee_id)
        if employee is None or not can_access_employee(current_user, employee):
            raise NotFoundError(f"Employee with id {employee_id} not found.")
        return employee

    def _resolve_target_company_id(
        self,
        requested_company_id: int | None,
        current_user: Employee,
    ) -> int:
        if current_user.is_super_admin:
            if requested_company_id is None:
                return self.company_repo.get_or_create_default().id
            if self.company_repo.get_by_id(requested_company_id) is None:
                raise NotFoundError(f"Company with id {requested_company_id} not found.")
            return requested_company_id

        if (
            requested_company_id is not None
            and requested_company_id != current_user.company_id
        ):
            raise ForbiddenError("You can only add employees to your own company.")
        return current_user.company_id

    def list_employees(
        self,
        current_user: Employee,
        company_id: int | None = None,
    ) -> list[EmployeeResponse]:
        """Full non-admin employee list for admins (scoped by company, admins excluded)."""
        scoped_company_id = resolve_company_scope(current_user, company_id)
        today = get_today_ist()
        alert_counts = self.repo.get_alert_counts(today, company_id=scoped_company_id)
        employees = self.repo.list_non_admin(company_id=scoped_company_id)
        return [
            self._to_response(emp, *alert_counts.get(emp.id, (0, 0)))
            for emp in employees
        ]

    def list_employee_summaries(
        self,
        current_user: Employee,
        company_id: int | None = None,
    ) -> list[EmployeeSummaryResponse]:
        """Restricted non-admin list (id, name, role only) for regular employees."""
        scoped_company_id = resolve_company_scope(current_user, company_id)
        employees = self.repo.list_non_admin(company_id=scoped_company_id)
        return [
            EmployeeSummaryResponse(id=emp.id, name=emp.name, role=emp.role)
            for emp in employees
        ]

    def get_employee(self, employee_id: int, current_user: Employee) -> EmployeeResponse:
        employee = self._get_scoped_employee(employee_id, current_user)
        today = get_today_ist()
        alert_counts = self.repo.get_alert_counts(today, company_id=employee.company_id)
        return self._to_response(employee, *alert_counts.get(employee.id, (0, 0)))

    def create_employee(
        self,
        data: EmployeeCreate,
        current_user: Employee,
    ) -> EmployeeResponse:
        target_company_id = self._resolve_target_company_id(data.company_id, current_user)
        normalized_email = str(data.email).strip().lower()
        normalized_username = data.username.strip().lower()

        if self.repo.get_by_username(normalized_username) is not None:
            raise ConflictError("An employee with this username already exists.")
        if self.repo.get_by_email(normalized_email) is not None:
            raise ConflictError("An employee with this email already exists.")

        employee = Employee(
            company_id=target_company_id,
            name=data.name,
            username=normalized_username,
            email=normalized_email,
            role=data.role,
            is_admin=False,  # Always false; no API can create an admin.
            is_super_admin=False,
            password_hash=hash_password(data.password),
        )
        try:
            self.repo.add(employee)
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("An employee with this username or email already exists.") from exc

        refreshed = self.repo.get_by_id(employee.id) or employee
        return self._to_response(refreshed)

    def send_alert(
        self,
        employee_id: int,
        data: EmployeeAlertRequest,
        current_user: Employee,
    ) -> dict[str, str]:
        employee = self._get_scoped_employee(employee_id, current_user)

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
        employee = self._get_scoped_employee(employee_id, current_admin)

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
