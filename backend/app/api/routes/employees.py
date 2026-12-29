from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.database import get_db
from app.models.employee import Employee
from app.schemas.employee import (
    EmployeeAlertRequest,
    EmployeeCreate,
    EmployeePasswordResetResponse,
    EmployeeResponse,
    EmployeeSummaryResponse,
)
from app.services.employee_service import EmployeeService

router = APIRouter(prefix="/employees", tags=["Employees"])


@router.get("", response_model=list[EmployeeResponse] | list[EmployeeSummaryResponse])
def list_employees(
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[EmployeeResponse] | list[EmployeeSummaryResponse]:
    service = EmployeeService(db)
    if current_user.is_admin:
        return service.list_employees()
    return service.list_employee_summaries()


@router.get(
    "/{employee_id}",
    response_model=EmployeeResponse,
    dependencies=[Depends(require_admin)],
)
def get_employee(employee_id: int, db: Session = Depends(get_db)) -> EmployeeResponse:
    return EmployeeService(db).get_employee(employee_id)


@router.post(
    "",
    response_model=EmployeeResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
def create_employee(
    payload: EmployeeCreate,
    db: Session = Depends(get_db),
) -> EmployeeResponse:
    return EmployeeService(db).create_employee(payload)


@router.post("/{employee_id}/alert", dependencies=[Depends(require_admin)])
def send_employee_alert(
    employee_id: int,
    payload: EmployeeAlertRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    return EmployeeService(db).send_alert(employee_id, payload)


@router.post("/{employee_id}/reset-password", response_model=EmployeePasswordResetResponse)
def reset_employee_password(
    employee_id: int,
    response: Response,
    current_admin: Employee = Depends(require_admin),
    db: Session = Depends(get_db),
) -> EmployeePasswordResetResponse:
    # Ensure the one-time temporary password is never cached by browsers or proxies.
    response.headers["Cache-Control"] = "no-store"
    return EmployeeService(db).reset_password(employee_id, current_admin)
