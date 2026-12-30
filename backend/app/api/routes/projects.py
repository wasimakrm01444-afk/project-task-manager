from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.database import get_db
from app.models.employee import Employee
from app.models.enums import TaskPriority, TaskStatus
from app.repositories.task_repository import SortOrder, TaskSortBy
from app.schemas.project import ProjectCreate, ProjectResponse, ProjectUpdate
from app.schemas.task import TaskResponse
from app.services.project_service import ProjectService
from app.services.task_service import TaskService

router = APIRouter(
    prefix="/projects",
    tags=["Projects"],
    dependencies=[Depends(get_current_user)],
)


@router.get("", response_model=list[ProjectResponse])
def list_projects(
    company_id: int | None = None,
    archived: bool = False,
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProjectResponse]:
    return ProjectService(db).list_projects(
        current_user,
        company_id=company_id,
        archived=archived,
    )


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: int,
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return ProjectService(db).get_project(project_id, current_user)


@router.post(
    "",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_project(
    payload: ProjectCreate,
    current_admin: Employee = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return ProjectService(db).create_project(payload, current_admin)


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    current_admin: Employee = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return ProjectService(db).update_project(project_id, payload, current_admin)


@router.post("/{project_id}/archive", response_model=ProjectResponse)
def archive_project(
    project_id: int,
    current_admin: Employee = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return ProjectService(db).archive_project(project_id, current_admin)


@router.post("/{project_id}/restore", response_model=ProjectResponse)
def restore_project(
    project_id: int,
    current_admin: Employee = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return ProjectService(db).restore_project(project_id, current_admin)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    current_admin: Employee = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Response:
    ProjectService(db).delete_project(project_id, current_admin)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{project_id}/tasks", response_model=list[TaskResponse])
def list_project_tasks(
    project_id: int,
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
    priority_filter: TaskPriority | None = Query(default=None, alias="priority"),
    assigned_to: int | None = None,
    unassigned: bool = False,
    search: str | None = None,
    sort_by: TaskSortBy = "created_at",
    sort_order: SortOrder | None = None,
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TaskResponse]:
    return TaskService(db).list_tasks_by_project(
        project_id,
        current_user=current_user,
        status=status_filter,
        priority=priority_filter,
        assigned_to=assigned_to,
        unassigned=unassigned,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
    )
