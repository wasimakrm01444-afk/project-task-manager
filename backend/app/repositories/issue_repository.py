from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.enums import IssueSeverity, IssueStatus
from app.models.issue import Issue, IssueActivity, IssueComment
from app.repositories.base import BaseRepository


class IssueRepository(BaseRepository[Issue]):
    def __init__(self, db: Session) -> None:
        super().__init__(db, Issue)

    def get_by_id(self, entity_id: int) -> Issue | None:
        stmt = (
            select(Issue)
            .options(
                joinedload(Issue.project),
                joinedload(Issue.task),
                joinedload(Issue.reporter),
                joinedload(Issue.assignee),
            )
            .where(Issue.id == entity_id)
        )
        return self.db.scalar(stmt)

    def list_by_project(
        self,
        project_id: int,
        *,
        status: IssueStatus | None = None,
        severity: IssueSeverity | None = None,
    ) -> list[Issue]:
        stmt = (
            select(Issue)
            .options(
                joinedload(Issue.task),
                joinedload(Issue.reporter),
                joinedload(Issue.assignee),
            )
            .where(Issue.project_id == project_id)
            .order_by(Issue.created_at.desc(), Issue.id.desc())
        )
        if status is not None:
            stmt = stmt.where(Issue.status == status)
        if severity is not None:
            stmt = stmt.where(Issue.severity == severity)
        return list(self.db.scalars(stmt).all())

    def list_comments(self, issue_id: int) -> list[IssueComment]:
        stmt = (
            select(IssueComment)
            .options(joinedload(IssueComment.author))
            .where(IssueComment.issue_id == issue_id)
            .order_by(IssueComment.created_at.asc(), IssueComment.id.asc())
        )
        return list(self.db.scalars(stmt).all())

    def list_activities(self, issue_id: int) -> list[IssueActivity]:
        stmt = (
            select(IssueActivity)
            .options(joinedload(IssueActivity.actor))
            .where(IssueActivity.issue_id == issue_id)
            .order_by(IssueActivity.created_at.desc(), IssueActivity.id.desc())
        )
        return list(self.db.scalars(stmt).all())
