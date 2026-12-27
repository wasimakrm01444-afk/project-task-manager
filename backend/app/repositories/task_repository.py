from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.task import Task
from app.repositories.base import BaseRepository


class TaskRepository(BaseRepository[Task]):
    def __init__(self, db: Session) -> None:
        super().__init__(db, Task)

    def list_by_project(self, project_id: int) -> list[Task]:
        stmt = (
            select(Task)
            .where(Task.project_id == project_id)
            .order_by(Task.id.asc())
        )
        return list(self.db.scalars(stmt).all())
