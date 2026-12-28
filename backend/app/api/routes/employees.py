from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.schemas.employee import EmployeeAlertRequest, EmployeeCreate, EmployeeResponse
from app.services.employee_service import EmployeeService

router = APIRouter(
    prefix="/employees",
    tags=["Employees"],
    dependencies=[Depends(get_current_user)],
)


@router.get("", response_model=list[EmployeeResponse])
def list_employees(db: Session = Depends(get_db)) -> list[EmployeeResponse]:
    return EmployeeService(db).list_employees()


@router.get("/{employee_id}", response_model=EmployeeResponse)
def get_employee(employee_id: int, db: Session = Depends(get_db)) -> EmployeeResponse:
    return EmployeeService(db).get_employee(employee_id)


@router.post("", response_model=EmployeeResponse, status_code=status.HTTP_201_CREATED)
def create_employee(
    payload: EmployeeCreate,
    db: Session = Depends(get_db),
) -> EmployeeResponse:
    return EmployeeService(db).create_employee(payload)


@router.post("/{employee_id}/alert")
def send_employee_alert(
    employee_id: int,
    payload: EmployeeAlertRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    return EmployeeService(db).send_alert(employee_id, payload)
