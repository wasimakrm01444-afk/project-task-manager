from typing import Literal

from sqlalchemy import case, nulls_last, or_, select
from sqlalchemy.orm import Session

from app.models.enums import TaskPriority, TaskStatus
from app.models.project import Project
from app.models.task import Task
from app.repositories.base import BaseRepository

TaskSortBy = Literal["created_at", "priority", "due_date"]
SortOrder = Literal["asc", "desc"]


def _escape_like_pattern(keyword: str) -> str:
    """Escape SQL LIKE wildcards so %, _, and \\ match literally."""
    return keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class TaskRepository(BaseRepository[Task]):
    def __init__(self, db: Session) -> None:
        super().__init__(db, Task)

    def list_by_project(self, project_id: int) -> list[Task]:
        return self.list_filtered(project_id=project_id, sort_by="created_at", sort_order="asc")

    def list_filtered(
        self,
        *,
        company_id: int | None = None,
        project_id: int | None = None,
        status: TaskStatus | None = None,
        assigned_to: int | None = None,
        unassigned: bool = False,
        search: str | None = None,
        sort_by: TaskSortBy = "created_at",
        sort_order: SortOrder | None = None,
    ) -> list[Task]:
        stmt = select(Task).join(Project, Project.id == Task.project_id)

        if company_id is not None:
            stmt = stmt.where(Project.company_id == company_id)

        if project_id is not None:
            stmt = stmt.where(Task.project_id == project_id)

        if status is not None:
            stmt = stmt.where(Task.status == status)

        if unassigned:
            stmt = stmt.where(Task.assigned_to.is_(None))
        elif assigned_to is not None:
            stmt = stmt.where(Task.assigned_to == assigned_to)

        if search is not None:
            cleaned = search.strip()
            if cleaned:
                pattern = f"%{_escape_like_pattern(cleaned)}%"
                stmt = stmt.where(
                    or_(
                        Task.title.ilike(pattern, escape="\\"),
                        Task.description.ilike(pattern, escape="\\"),
                    )
                )

        # Default sort direction: earliest due date first; newest created / highest priority first.
        effective_order: SortOrder = sort_order or ("asc" if sort_by == "due_date" else "desc")

        if sort_by == "priority":
            # Rank priorities explicitly: Low=1, Medium=2, High=3.
            priority_rank = case(
                (Task.priority == TaskPriority.LOW, 1),
                (Task.priority == TaskPriority.MEDIUM, 2),
                (Task.priority == TaskPriority.HIGH, 3),
                else_=0,
            )
            order_expr = priority_rank.asc() if effective_order == "asc" else priority_rank.desc()
            stmt = stmt.order_by(order_expr, Task.id.asc())
        elif sort_by == "due_date":
            date_expr = Task.due_date.asc() if effective_order == "asc" else Task.due_date.desc()
            stmt = stmt.order_by(nulls_last(date_expr), Task.id.asc())
        else:
            created_expr = Task.created_at.asc() if effective_order == "asc" else Task.created_at.desc()
            id_tiebreaker = Task.id.asc() if effective_order == "asc" else Task.id.desc()
            stmt = stmt.order_by(created_expr, id_tiebreaker)

        return list(self.db.scalars(stmt).all())
