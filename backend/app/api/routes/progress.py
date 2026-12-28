from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.schemas.progress import ProgressResponse
from app.services.progress_service import ProgressService

router = APIRouter(
    prefix="/progress",
    tags=["Progress"],
    dependencies=[Depends(get_current_user)],
)


@router.get("", response_model=ProgressResponse)
def get_progress(db: Session = Depends(get_db)) -> ProgressResponse:
    return ProgressService(db).get_progress()
