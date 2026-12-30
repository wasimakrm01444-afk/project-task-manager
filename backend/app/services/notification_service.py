import math
from collections.abc import Iterable

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.employee import Employee
from app.models.enums import NotificationType, TaskStatus
from app.models.notification import Notification
from app.models.project import Project
from app.models.task import Task
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.notification_repository import NotificationRepository
from app.schemas.notification import (
    MarkAllReadResponse,
    NotificationListResponse,
    NotificationResponse,
    UnreadCountResponse,
)

MAX_MESSAGE_LENGTH = 500


def _truncate_message(text: str) -> str:
    cleaned = text.strip()
    if len(cleaned) <= MAX_MESSAGE_LENGTH:
        return cleaned
    return cleaned[: MAX_MESSAGE_LENGTH - 3] + "..."


class NotificationService:
    """Reusable notification creator and inbox service.

    Creation helpers add rows to the current SQLAlchemy session without
    committing so callers keep domain updates and notifications atomic in one
    transaction.
    """

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = NotificationRepository(db)
        self.employee_repo = EmployeeRepository(db)

    def _to_response(self, item: Notification) -> NotificationResponse:
        return NotificationResponse(
            id=item.id,
            recipient_id=item.recipient_id,
            actor_id=item.actor_id,
            actor_name=item.actor.name if item.actor is not None else None,
            type=item.type,
            message=item.message,
            task_id=item.task_id,
            task_title=item.task.title if item.task is not None else None,
            project_id=item.project_id,
            project_name=item.project.name if item.project is not None else None,
            is_read=item.is_read,
            created_at=item.created_at,
        )

    def _create_for_recipients(
        self,
        recipients: Iterable[Employee],
        *,
        company_id: int,
        actor: Employee | None,
        notification_type: NotificationType,
        message: str,
        task_id: int | None = None,
        project_id: int | None = None,
    ) -> list[Notification]:
        """Queue notifications in the active transaction (deduped, same-company, never self)."""
        actor_id = actor.id if actor is not None else None
        trimmed_message = _truncate_message(message)
        seen_ids: set[int] = set()
        created: list[Notification] = []

        for recipient in recipients:
            if recipient.id in seen_ids:
                continue
            seen_ids.add(recipient.id)

            # Never notify the user who performed the action.
            if actor_id is not None and recipient.id == actor_id:
                continue

            # Enforce strict company isolation for every notification.
            if recipient.company_id != company_id:
                continue

            notification = Notification(
                recipient_id=recipient.id,
                actor_id=actor_id,
                type=notification_type,
                message=trimmed_message,
                task_id=task_id,
                project_id=project_id,
                is_read=False,
            )
            self.repo.add(notification)
            created.append(notification)

        return created

    def notify_task_assigned(
        self,
        *,
        task: Task,
        project: Project,
        actor: Employee,
        new_assignee: Employee,
        reassigned: bool = False,
    ) -> list[Notification]:
        """Notify an employee when a task is assigned or reassigned to them."""
        notif_type = (
            NotificationType.TASK_REASSIGNED
            if reassigned
            else NotificationType.TASK_ASSIGNED
        )
        verb = "reassigned" if reassigned else "assigned"
        message = (
            f'{actor.name} {verb} you task "{task.title}" in {project.name}.'
        )
        return self._create_for_recipients(
            [new_assignee],
            company_id=project.company_id,
            actor=actor,
            notification_type=notif_type,
            message=message,
            task_id=task.id,
            project_id=project.id,
        )

    def notify_task_status_changed(
        self,
        *,
        task: Task,
        project: Project,
        actor: Employee,
        old_status: TaskStatus,
        new_status: TaskStatus,
    ) -> list[Notification]:
        """Notify task assignee and the project company's admins when status changes."""
        if old_status == new_status:
            return []

        recipients: list[Employee] = []
        if task.assigned_to is not None:
            assignee = self.employee_repo.get_by_id(task.assigned_to)
            if assignee is not None:
                recipients.append(assignee)

        recipients.extend(self.employee_repo.list_admins_in_company(project.company_id))

        message = (
            f'{actor.name} changed status of "{task.title}" in {project.name} '
            f"from {old_status.value} to {new_status.value}."
        )
        return self._create_for_recipients(
            recipients,
            company_id=project.company_id,
            actor=actor,
            notification_type=NotificationType.TASK_STATUS_CHANGED,
            message=message,
            task_id=task.id,
            project_id=project.id,
        )

    # Reusable helpers prepared for future Issues and Comments modules (not wired yet).
    def notify_issue_raised(
        self,
        *,
        project: Project,
        actor: Employee,
        recipients: Iterable[Employee],
        issue_title: str,
        task_id: int | None = None,
    ) -> list[Notification]:
        message = f'{actor.name} raised issue "{issue_title}" in {project.name}.'
        return self._create_for_recipients(
            recipients,
            company_id=project.company_id,
            actor=actor,
            notification_type=NotificationType.ISSUE_RAISED,
            message=message,
            task_id=task_id,
            project_id=project.id,
        )

    def notify_issue_assigned(
        self,
        *,
        project: Project,
        actor: Employee,
        assignee: Employee,
        issue_title: str,
        task_id: int | None = None,
    ) -> list[Notification]:
        message = f'{actor.name} assigned you issue "{issue_title}" in {project.name}.'
        return self._create_for_recipients(
            [assignee],
            company_id=project.company_id,
            actor=actor,
            notification_type=NotificationType.ISSUE_ASSIGNED,
            message=message,
            task_id=task_id,
            project_id=project.id,
        )

    def notify_issue_status_changed(
        self,
        *,
        project: Project,
        actor: Employee,
        recipients: Iterable[Employee],
        issue_title: str,
        old_status: str,
        new_status: str,
        task_id: int | None = None,
    ) -> list[Notification]:
        if old_status == new_status:
            return []
        message = (
            f'{actor.name} changed status of issue "{issue_title}" in {project.name} '
            f"from {old_status} to {new_status}."
        )
        return self._create_for_recipients(
            recipients,
            company_id=project.company_id,
            actor=actor,
            notification_type=NotificationType.ISSUE_STATUS_CHANGED,
            message=message,
            task_id=task_id,
            project_id=project.id,
        )

    def notify_comment_mention(
        self,
        *,
        project: Project,
        actor: Employee,
        mentioned_employees: Iterable[Employee],
        context_title: str,
        task_id: int | None = None,
    ) -> list[Notification]:
        message = f'{actor.name} mentioned you in a comment on "{context_title}".'
        return self._create_for_recipients(
            mentioned_employees,
            company_id=project.company_id,
            actor=actor,
            notification_type=NotificationType.COMMENT_MENTION,
            message=message,
            task_id=task_id,
            project_id=project.id,
        )

    def list_for_user(
        self,
        current_user: Employee,
        *,
        unread_only: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> NotificationListResponse:
        items, total = self.repo.list_for_recipient(
            current_user.id,
            unread_only=unread_only,
            page=page,
            page_size=page_size,
        )
        unread_count = self.repo.count_unread(current_user.id)
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return NotificationListResponse(
            items=[self._to_response(item) for item in items],
            total=total,
            unread_count=unread_count,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    def get_unread_count(self, current_user: Employee) -> UnreadCountResponse:
        return UnreadCountResponse(unread_count=self.repo.count_unread(current_user.id))

    def mark_read(
        self,
        notification_id: int,
        current_user: Employee,
    ) -> NotificationResponse:
        item = self.repo.get_for_recipient(notification_id, current_user.id)
        if item is None:
            raise NotFoundError(f"Notification with id {notification_id} not found.")
        if not item.is_read:
            item.is_read = True
            self.db.commit()
            item = self.repo.get_for_recipient(notification_id, current_user.id) or item
        return self._to_response(item)

    def mark_all_read(self, current_user: Employee) -> MarkAllReadResponse:
        updated_count = self.repo.mark_all_read(current_user.id)
        self.db.commit()
        return MarkAllReadResponse(updated_count=updated_count, unread_count=0)
