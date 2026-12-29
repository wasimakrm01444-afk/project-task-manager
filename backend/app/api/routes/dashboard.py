from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.database import get_db
from app.models.employee import Employee
from app.schemas.dashboard import DashboardResponse, EmployeeDashboardResponse
from app.services.dashboard_service import DashboardService

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("", response_model=DashboardResponse)
def get_dashboard(
    company_id: int | None = None,
    current_admin: Employee = Depends(require_admin),
    db: Session = Depends(get_db),
) -> DashboardResponse:
    return DashboardService(db).get_summary(current_user=current_admin, company_id=company_id)


@router.get("/me", response_model=EmployeeDashboardResponse)
def get_my_dashboard(
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmployeeDashboardResponse:
    # Always scoped to the authenticated cookie user, never a client-supplied ID.
    return DashboardService(db).get_my_dashboard(current_user.id)
