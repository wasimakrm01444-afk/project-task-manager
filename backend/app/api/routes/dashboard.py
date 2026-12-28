from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.database import get_db
from app.models.employee import Employee
from app.schemas.dashboard import DashboardResponse, EmployeeDashboardResponse
from app.services.dashboard_service import DashboardService

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get(
    "",
    response_model=DashboardResponse,
    dependencies=[Depends(require_admin)],
)
def get_dashboard(db: Session = Depends(get_db)) -> DashboardResponse:
    return DashboardService(db).get_summary()


@router.get("/me", response_model=EmployeeDashboardResponse)
def get_my_dashboard(
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmployeeDashboardResponse:
    # Always scoped to the authenticated cookie user, never a client-supplied ID.
    return DashboardService(db).get_my_dashboard(current_user.id)
