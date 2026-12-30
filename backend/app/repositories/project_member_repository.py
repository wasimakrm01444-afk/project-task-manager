from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.project_member import ProjectMember
from app.repositories.base import BaseRepository


class ProjectMemberRepository(BaseRepository[ProjectMember]):
    def __init__(self, db: Session) -> None:
        super().__init__(db, ProjectMember)

    def get_membership(self, project_id: int, employee_id: int) -> ProjectMember | None:
        stmt = (
            select(ProjectMember)
            .options(joinedload(ProjectMember.employee))
            .where(
                ProjectMember.project_id == project_id,
                ProjectMember.employee_id == employee_id,
            )
        )
        return self.db.scalar(stmt)

    def is_member(self, project_id: int, employee_id: int) -> bool:
        stmt = select(ProjectMember.id).where(
            ProjectMember.project_id == project_id,
            ProjectMember.employee_id == employee_id,
        )
        return self.db.scalar(stmt) is not None

    def ensure_member(self, project_id: int, employee_id: int) -> ProjectMember:
        existing = self.get_membership(project_id, employee_id)
        if existing is not None:
            return existing
        member = ProjectMember(project_id=project_id, employee_id=employee_id)
        self.db.add(member)
        self.db.flush()
        return member

    def list_by_project(self, project_id: int) -> list[ProjectMember]:
        stmt = (
            select(ProjectMember)
            .options(joinedload(ProjectMember.employee))
            .where(ProjectMember.project_id == project_id)
            .order_by(ProjectMember.added_at.asc(), ProjectMember.id.asc())
        )
        return list(self.db.scalars(stmt).all())
