from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.project import Project
from app.repositories.base import BaseRepository


class ProjectRepository(BaseRepository[Project]):
    def __init__(self, db: Session) -> None:
        super().__init__(db, Project)

    def get_by_id(self, entity_id: int) -> Project | None:
        stmt = (
            select(Project)
            .options(joinedload(Project.company))
            .where(Project.id == entity_id)
        )
        return self.db.scalar(stmt)

    def list_all(self, company_id: int | None = None) -> list[Project]:
        stmt = select(Project).options(joinedload(Project.company)).order_by(Project.id.asc())
        if company_id is not None:
            stmt = stmt.where(Project.company_id == company_id)
        return list(self.db.scalars(stmt).all())
