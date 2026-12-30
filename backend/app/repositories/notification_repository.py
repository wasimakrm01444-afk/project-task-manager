from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, joinedload

from app.models.notification import Notification
from app.repositories.base import BaseRepository


class NotificationRepository(BaseRepository[Notification]):
    def __init__(self, db: Session) -> None:
        super().__init__(db, Notification)

    def get_for_recipient(
        self,
        notification_id: int,
        recipient_id: int,
    ) -> Notification | None:
        stmt = (
            select(Notification)
            .options(
                joinedload(Notification.actor),
                joinedload(Notification.task),
                joinedload(Notification.project),
            )
            .where(
                Notification.id == notification_id,
                Notification.recipient_id == recipient_id,
            )
        )
        return self.db.scalar(stmt)

    def list_for_recipient(
        self,
        recipient_id: int,
        *,
        unread_only: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Notification], int]:
        count_stmt = select(func.count(Notification.id)).where(
            Notification.recipient_id == recipient_id
        )
        items_stmt = (
            select(Notification)
            .options(
                joinedload(Notification.actor),
                joinedload(Notification.task),
                joinedload(Notification.project),
            )
            .where(Notification.recipient_id == recipient_id)
        )

        if unread_only:
            count_stmt = count_stmt.where(Notification.is_read.is_(False))
            items_stmt = items_stmt.where(Notification.is_read.is_(False))

        total = int(self.db.scalar(count_stmt) or 0)
        offset = (page - 1) * page_size
        items_stmt = (
            items_stmt.order_by(Notification.created_at.desc(), Notification.id.desc())
            .offset(offset)
            .limit(page_size)
        )
        items = list(self.db.scalars(items_stmt).all())
        return items, total

    def count_unread(self, recipient_id: int) -> int:
        stmt = select(func.count(Notification.id)).where(
            Notification.recipient_id == recipient_id,
            Notification.is_read.is_(False),
        )
        return int(self.db.scalar(stmt) or 0)

    def mark_all_read(self, recipient_id: int) -> int:
        stmt = (
            update(Notification)
            .where(
                Notification.recipient_id == recipient_id,
                Notification.is_read.is_(False),
            )
            .values(is_read=True)
        )
        result = self.db.execute(stmt)
        return int(result.rowcount or 0)
