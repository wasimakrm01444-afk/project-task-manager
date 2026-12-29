from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.database import get_db
from app.models.employee import Employee
from app.schemas.progress import ProgressResponse
from app.services.progress_service import ProgressService

router = APIRouter(prefix="/progress", tags=["Progress"])


@router.get("", response_model=ProgressResponse)
def get_progress(
    company_id: int | None = None,
    current_admin: Employee = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ProgressResponse:
    return ProgressService(db).get_progress(current_user=current_admin, company_id=company_id)
