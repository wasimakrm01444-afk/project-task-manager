from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.database import get_db
from app.models.employee import Employee
from app.schemas.views import CalendarResponse, WorkloadResponse
from app.services.views_service import ViewsService

router = APIRouter(tags=["Manager Views"])


@router.get("/workload", response_model=WorkloadResponse)
def get_workload_board(
    company_id: int | None = None,
    current_admin: Employee = Depends(require_admin),
    db: Session = Depends(get_db),
) -> WorkloadResponse:
    return ViewsService(db).get_workload(current_admin, company_id=company_id)


@router.get("/calendar", response_model=CalendarResponse)
def get_calendar_view(
    month: str | None = None,
    company_id: int | None = None,
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CalendarResponse:
    return ViewsService(db).get_calendar(
        current_user,
        month=month,
        company_id=company_id,
    )
