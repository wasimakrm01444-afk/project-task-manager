from datetime import date

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, joinedload

from app.models.enums import TaskStatus
from app.models.project import Project
from app.models.task import Task
from app.repositories.base import BaseRepository


class ProjectRepository(BaseRepository[Project]):
    def __init__(self, db: Session) -> None:
        super().__init__(db, Project)

    def get_by_id(self, entity_id: int) -> Project | None:
        stmt = (
            select(Project)
            .options(joinedload(Project.company), joinedload(Project.archiver))
            .where(Project.id == entity_id)
        )
        return self.db.scalar(stmt)

    def lock_for_update(self, project_id: int) -> None:
        """Acquire a row lock on the project to serialize Kanban column reordering."""
        stmt = select(Project.id).where(Project.id == project_id).with_for_update()
        self.db.scalar(stmt)

    def list_all(
        self,
        company_id: int | None = None,
        *,
        archived: bool = False,
    ) -> list[Project]:
        stmt = (
            select(Project)
            .options(joinedload(Project.company), joinedload(Project.archiver))
            .order_by(Project.id.asc())
        )
        if archived:
            stmt = stmt.where(Project.archived_at.is_not(None))
        else:
            stmt = stmt.where(Project.archived_at.is_(None))
        if company_id is not None:
            stmt = stmt.where(Project.company_id == company_id)
        return list(self.db.scalars(stmt).all())

    def get_health_stats(
        self,
        project_ids: list[int],
        today: date,
    ) -> dict[int, tuple[int, int, int]]:
        """Return {project_id: (total, completed, overdue_open)}."""
        if not project_ids:
            return {}
        completed_expr = case((Task.status == TaskStatus.COMPLETED, 1), else_=0)
        overdue_expr = case(
            (
                (Task.status != TaskStatus.COMPLETED)
                & Task.due_date.is_not(None)
                & (Task.due_date < today),
                1,
            ),
            else_=0,
        )
        stmt = (
            select(
                Task.project_id,
                func.count(Task.id),
                func.coalesce(func.sum(completed_expr), 0),
                func.coalesce(func.sum(overdue_expr), 0),
            )
            .where(Task.project_id.in_(project_ids))
            .group_by(Task.project_id)
        )
        return {
            int(pid): (int(total), int(completed), int(overdue))
            for pid, total, completed, overdue in self.db.execute(stmt).all()
        }
