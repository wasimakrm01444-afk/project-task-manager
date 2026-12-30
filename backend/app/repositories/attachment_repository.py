from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.attachment import Attachment
from app.repositories.base import BaseRepository


class AttachmentRepository(BaseRepository[Attachment]):
    def __init__(self, db: Session) -> None:
        super().__init__(db, Attachment)

    def get_by_id(self, entity_id: int) -> Attachment | None:
        stmt = (
            select(Attachment)
            .options(
                joinedload(Attachment.project),
                joinedload(Attachment.task),
                joinedload(Attachment.uploader),
            )
            .where(Attachment.id == entity_id)
        )
        return self.db.scalar(stmt)

    def list_by_project(
        self,
        project_id: int,
        *,
        task_id: int | None = None,
    ) -> list[Attachment]:
        stmt = (
            select(Attachment)
            .options(joinedload(Attachment.task), joinedload(Attachment.uploader))
            .where(Attachment.project_id == project_id)
            .order_by(Attachment.created_at.desc(), Attachment.id.desc())
        )
        if task_id is not None:
            stmt = stmt.where(Attachment.task_id == task_id)
        return list(self.db.scalars(stmt).all())
