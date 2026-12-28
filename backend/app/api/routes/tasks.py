from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.database import get_db
from app.models.employee import Employee
from app.models.enums import TaskStatus
from app.repositories.task_repository import SortOrder, TaskSortBy
from app.schemas.task import TaskCreate, TaskResponse, TaskUpdate
from app.services.task_service import TaskService

router = APIRouter(
    prefix="/tasks",
    tags=["Tasks"],
    dependencies=[Depends(get_current_user)],
)


@router.get("", response_model=list[TaskResponse])
def list_tasks(
    project_id: int | None = None,
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
    assigned_to: int | None = None,
    unassigned: bool = False,
    search: str | None = None,
    sort_by: TaskSortBy = "created_at",
    sort_order: SortOrder | None = None,
    db: Session = Depends(get_db),
) -> list[TaskResponse]:
    return TaskService(db).list_tasks(
        project_id=project_id,
        status=status_filter,
        assigned_to=assigned_to,
        unassigned=unassigned,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
def create_task(
    payload: TaskCreate,
    db: Session = Depends(get_db),
) -> TaskResponse:
    return TaskService(db).create_task(payload)


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(task_id: int, db: Session = Depends(get_db)) -> TaskResponse:
    return TaskService(db).get_task(task_id)


@router.patch("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    payload: TaskUpdate,
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskResponse:
    return TaskService(db).update_task(task_id, payload, current_user=current_user)


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
)
def delete_task(task_id: int, db: Session = Depends(get_db)) -> Response:
    TaskService(db).delete_task(task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{task_id}/remind", dependencies=[Depends(require_admin)])
def send_task_reminder(task_id: int, db: Session = Depends(get_db)) -> dict[str, str]:
    return TaskService(db).send_overdue_reminder(task_id)
