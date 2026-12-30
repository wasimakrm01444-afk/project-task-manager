from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.employee import Employee
from app.schemas.search import SearchResponse
from app.services.search_service import SearchService

router = APIRouter(
    prefix="/search",
    tags=["Search"],
    dependencies=[Depends(get_current_user)],
)


@router.get("", response_model=SearchResponse)
def global_search(
    q: str = Query(default="", max_length=120),
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SearchResponse:
    return SearchService(db).search(q, current_user)
