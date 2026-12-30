from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.issue import Issue
from app.models.project import Project
from app.models.task import Task


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class SearchRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def search_projects(
        self,
        pattern: str,
        *,
        company_id: int | None = None,
        limit: int = 8,
    ) -> list[Project]:
        stmt = (
            select(Project)
            .where(
                or_(
                    Project.name.ilike(pattern, escape="\\"),
                    Project.description.ilike(pattern, escape="\\"),
                )
            )
            .order_by(Project.updated_at.desc(), Project.id.desc())
            .limit(limit)
        )
        if company_id is not None:
            stmt = stmt.where(Project.company_id == company_id)
        return list(self.db.scalars(stmt).all())

    def search_tasks(
        self,
        pattern: str,
        *,
        company_id: int | None = None,
        limit: int = 8,
    ) -> list[tuple[Task, str]]:
        stmt = (
            select(Task, Project.name)
            .join(Project, Project.id == Task.project_id)
            .where(
                or_(
                    Task.title.ilike(pattern, escape="\\"),
                    Task.description.ilike(pattern, escape="\\"),
                )
            )
            .order_by(Task.updated_at.desc(), Task.id.desc())
            .limit(limit)
        )
        if company_id is not None:
            stmt = stmt.where(Project.company_id == company_id)
        return [(t, pname) for t, pname in self.db.execute(stmt).all()]

    def search_issues(
        self,
        pattern: str,
        *,
        company_id: int | None = None,
        limit: int = 8,
    ) -> list[tuple[Issue, str]]:
        stmt = (
            select(Issue, Project.name)
            .join(Project, Project.id == Issue.project_id)
            .where(
                or_(
                    Issue.title.ilike(pattern, escape="\\"),
                    Issue.description.ilike(pattern, escape="\\"),
                )
            )
            .order_by(Issue.updated_at.desc(), Issue.id.desc())
            .limit(limit)
        )
        if company_id is not None:
            stmt = stmt.where(Project.company_id == company_id)
        return [(i, pname) for i, pname in self.db.execute(stmt).all()]

    def build_pattern(self, query: str) -> str:
        return f"%{_escape_like(query)}%"
