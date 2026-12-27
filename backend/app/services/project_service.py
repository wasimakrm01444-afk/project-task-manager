from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.project import Project
from app.repositories.project_repository import ProjectRepository
from app.schemas.project import ProjectCreate, ProjectUpdate


class ProjectService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ProjectRepository(db)

    def list_projects(self) -> list[Project]:
        return self.repo.list_all()

    def get_project(self, project_id: int) -> Project:
        project = self.repo.get_by_id(project_id)
        if project is None:
            raise NotFoundError(f"Project with id {project_id} not found.")
        return project

    def create_project(self, data: ProjectCreate) -> Project:
        project = Project(
            name=data.name,
            description=data.description,
        )
        self.repo.add(project)
        self.db.commit()
        self.db.refresh(project)
        return project

    def update_project(self, project_id: int, data: ProjectUpdate) -> Project:
        project = self.get_project(project_id)
        changes = data.model_dump(exclude_unset=True)

        if "name" in changes:
            project.name = changes["name"]
        if "description" in changes:
            project.description = changes["description"]

        self.db.commit()
        self.db.refresh(project)
        return project

    def delete_project(self, project_id: int) -> None:
        project = self.get_project(project_id)
        self.repo.delete(project)
        self.db.commit()
