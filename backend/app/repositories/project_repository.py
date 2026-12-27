from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.project import Project
from app.repositories.base import BaseRepository


class ProjectRepository(BaseRepository[Project]):
    def __init__(self, db: Session) -> None:
        super().__init__(db, Project)

    def list_all(self) -> list[Project]:
        stmt = select(Project).order_by(Project.id.asc())
        return list(self.db.scalars(stmt).all())
