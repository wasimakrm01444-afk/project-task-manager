from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_super_admin
from app.core.database import get_db
from app.models.employee import Employee
from app.schemas.company import CompanyCreate, CompanyResponse, CompanyUpdate
from app.services.company_service import CompanyService

router = APIRouter(prefix="/companies", tags=["Companies"])


@router.get("", response_model=list[CompanyResponse])
def list_companies(
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CompanyResponse]:
    return CompanyService(db).list_companies(current_user)


@router.post(
    "",
    response_model=CompanyResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_super_admin)],
)
def create_company(
    payload: CompanyCreate,
    db: Session = Depends(get_db),
) -> CompanyResponse:
    return CompanyService(db).create_company(payload)


@router.patch(
    "/{company_id}",
    response_model=CompanyResponse,
    dependencies=[Depends(require_super_admin)],
)
def update_company(
    company_id: int,
    payload: CompanyUpdate,
    db: Session = Depends(get_db),
) -> CompanyResponse:
    return CompanyService(db).update_company(company_id, payload)
