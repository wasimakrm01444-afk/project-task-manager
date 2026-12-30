from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.dates import get_today_ist
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.permissions import can_access_project, resolve_company_scope
from app.models.employee import Employee
from app.models.project import Project
from app.repositories.company_repository import CompanyRepository
from app.repositories.project_repository import ProjectRepository
from app.schemas.project import ProjectCreate, ProjectResponse, ProjectUpdate


def compute_project_health(open_tasks: int, overdue_tasks: int) -> str:
    """Delayed if >25% of open tasks are overdue; At risk if any is overdue; else On track."""
    if open_tasks > 0 and overdue_tasks * 4 > open_tasks:
        return "Delayed"
    if overdue_tasks > 0:
        return "At risk"
    return "On track"


class ProjectService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ProjectRepository(db)
        self.company_repo = CompanyRepository(db)

    def _to_responses(self, projects: list[Project]) -> list[ProjectResponse]:
        if not projects:
            return []
        stats = self.repo.get_health_stats([p.id for p in projects], get_today_ist())
        results: list[ProjectResponse] = []
        for p in projects:
            total, completed, overdue = stats.get(p.id, (0, 0, 0))
            open_tasks = total - completed
            progress_pct = round((completed / total) * 100) if total > 0 else 0
            results.append(
                ProjectResponse(
                    id=p.id,
                    company_id=p.company_id,
                    company_name=p.company_name,
                    name=p.name,
                    description=p.description,
                    archived_at=p.archived_at,
                    archived_by=p.archived_by,
                    archived_by_name=p.archived_by_name,
                    is_archived=p.is_archived,
                    total_tasks=total,
                    completed_tasks=completed,
                    open_tasks=open_tasks,
                    overdue_tasks=overdue,
                    progress_percent=progress_pct,
                    health=compute_project_health(open_tasks, overdue),
                    created_at=p.created_at,
                    updated_at=p.updated_at,
                )
            )
        return results

    def _to_response(self, project: Project) -> ProjectResponse:
        return self._to_responses([project])[0]

    def _resolve_target_company_id(
        self,
        requested_company_id: int | None,
        current_user: Employee,
    ) -> int:
        if current_user.is_super_admin:
            if requested_company_id is None:
                return self.company_repo.get_or_create_default().id
            if self.company_repo.get_by_id(requested_company_id) is None:
                raise NotFoundError(f"Company with id {requested_company_id} not found.")
            return requested_company_id

        if (
            requested_company_id is not None
            and requested_company_id != current_user.company_id
        ):
            raise ForbiddenError("You can only create projects in your own company.")
        return current_user.company_id

    def list_projects(
        self,
        current_user: Employee,
        company_id: int | None = None,
        *,
        archived: bool = False,
    ) -> list[ProjectResponse]:
        scoped_company_id = resolve_company_scope(current_user, company_id)
        projects = self.repo.list_all(company_id=scoped_company_id, archived=archived)
        return self._to_responses(projects)

    def _get_scoped_entity(self, project_id: int, current_user: Employee) -> Project:
        project = self.repo.get_by_id(project_id)
        if project is None or not can_access_project(current_user, project):
            raise NotFoundError(f"Project with id {project_id} not found.")
        return project

    def get_project(self, project_id: int, current_user: Employee) -> ProjectResponse:
        return self._to_response(self._get_scoped_entity(project_id, current_user))

    def create_project(self, data: ProjectCreate, current_user: Employee) -> ProjectResponse:
        target_company_id = self._resolve_target_company_id(data.company_id, current_user)
        project = Project(
            company_id=target_company_id,
            name=data.name,
            description=data.description,
        )
        self.repo.add(project)
        self.db.commit()
        return self._to_response(self.repo.get_by_id(project.id) or project)

    def update_project(
        self,
        project_id: int,
        data: ProjectUpdate,
        current_user: Employee,
    ) -> ProjectResponse:
        project = self._get_scoped_entity(project_id, current_user)
        if project.archived_at is not None:
            raise ConflictError(
                "Archived projects are read-only. Restore the project before editing."
            )
        changes = data.model_dump(exclude_unset=True)

        if "name" in changes:
            project.name = changes["name"]
        if "description" in changes:
            project.description = changes["description"]

        self.db.commit()
        return self._to_response(self.repo.get_by_id(project.id) or project)

    def archive_project(self, project_id: int, current_user: Employee) -> ProjectResponse:
        project = self._get_scoped_entity(project_id, current_user)
        if project.archived_at is not None:
            raise ConflictError("Project is already archived.")
        project.archived_at = datetime.now(timezone.utc)
        project.archived_by = current_user.id
        self.db.commit()
        self.db.expire(project)
        return self._to_response(self.repo.get_by_id(project.id) or project)

    def restore_project(self, project_id: int, current_user: Employee) -> ProjectResponse:
        project = self._get_scoped_entity(project_id, current_user)
        if project.archived_at is None:
            raise ConflictError("Project is not archived.")
        project.archived_at = None
        project.archived_by = None
        self.db.commit()
        self.db.expire(project)
        return self._to_response(self.repo.get_by_id(project.id) or project)

    def delete_project(self, project_id: int, current_user: Employee) -> None:
        project = self._get_scoped_entity(project_id, current_user)
        if project.archived_at is not None:
            raise ConflictError(
                "Archived projects cannot be deleted. Restore the project first."
            )
        self.repo.delete(project)
        self.db.commit()
