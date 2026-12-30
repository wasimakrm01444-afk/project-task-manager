import re
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.exceptions import (
    BusinessValidationError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)
from app.core.permissions import can_access_project, can_assign_employee_to_project
from app.models.employee import Employee
from app.models.enums import IssueActivityAction, IssueStatus
from app.models.issue import Issue, IssueActivity, IssueComment
from app.models.project import Project
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.issue_repository import IssueRepository
from app.repositories.project_member_repository import ProjectMemberRepository
from app.repositories.project_repository import ProjectRepository
from app.repositories.task_repository import TaskRepository
from app.schemas.issue import (
    IssueActivityResponse,
    IssueCommentCreate,
    IssueCommentResponse,
    IssueCreate,
    IssueDetailResponse,
    IssueResponse,
    IssueUpdate,
)
from app.services.notification_service import NotificationService

MENTION_PATTERN = re.compile(r"(?<![\w@])@([a-zA-Z0-9._-]+)")
CLOSED_STATUSES = {IssueStatus.RESOLVED, IssueStatus.CLOSED}


def extract_mentioned_usernames(text: str) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for match in MENTION_PATTERN.finditer(text):
        username = match.group(1).lower()
        if username not in seen:
            seen.add(username)
            ordered.append(username)
    return ordered


class IssueService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = IssueRepository(db)
        self.project_repo = ProjectRepository(db)
        self.member_repo = ProjectMemberRepository(db)
        self.employee_repo = EmployeeRepository(db)
        self.task_repo = TaskRepository(db)
        self.notification_service = NotificationService(db)

    def _get_scoped_project(self, project_id: int, current_user: Employee) -> Project:
        project = self.project_repo.get_by_id(project_id)
        if project is None or not can_access_project(current_user, project):
            raise NotFoundError(f"Project with id {project_id} not found.")
        return project

    def _get_scoped_issue(self, issue_id: int, current_user: Employee) -> Issue:
        issue = self.repo.get_by_id(issue_id)
        if issue is None or issue.project is None or not can_access_project(current_user, issue.project):
            raise NotFoundError(f"Issue with id {issue_id} not found.")
        return issue

    def _ensure_not_archived(self, project: Project) -> None:
        if project.archived_at is not None:
            raise ConflictError(
                "This project is archived and read-only. Restore the project to make changes."
            )

    def _ensure_member_or_admin(self, project: Project, current_user: Employee) -> None:
        if current_user.is_admin:
            return
        if not self.member_repo.is_member(project.id, current_user.id):
            raise ForbiddenError("Only project members and admins can perform this action.")

    def _record_activity(
        self,
        issue_id: int,
        actor_id: int | None,
        action: IssueActivityAction,
        old_value: str | None = None,
        new_value: str | None = None,
    ) -> None:
        self.db.add(
            IssueActivity(
                issue_id=issue_id,
                actor_id=actor_id,
                action=action,
                old_value=old_value,
                new_value=new_value,
            )
        )

    def _to_response(self, issue: Issue) -> IssueResponse:
        return IssueResponse(
            id=issue.id,
            project_id=issue.project_id,
            task_id=issue.task_id,
            task_title=issue.task.title if issue.task is not None else None,
            reporter_id=issue.reporter_id,
            reporter_name=issue.reporter.name if issue.reporter is not None else None,
            assigned_to=issue.assigned_to,
            assignee_name=issue.assignee.name if issue.assignee is not None else None,
            title=issue.title,
            description=issue.description,
            severity=issue.severity,
            status=issue.status,
            resolved_at=issue.resolved_at,
            closed_at=issue.closed_at,
            created_at=issue.created_at,
            updated_at=issue.updated_at,
        )

    def _to_detail_response(self, issue: Issue) -> IssueDetailResponse:
        comments = self.repo.list_comments(issue.id)
        activities = self.repo.list_activities(issue.id)
        return IssueDetailResponse(
            **self._to_response(issue).model_dump(),
            comments=[
                IssueCommentResponse(
                    id=c.id,
                    issue_id=c.issue_id,
                    author_id=c.author_id,
                    author_name=c.author.name if c.author is not None else None,
                    body=c.body,
                    created_at=c.created_at,
                )
                for c in comments
            ],
            activities=[
                IssueActivityResponse(
                    id=a.id,
                    issue_id=a.issue_id,
                    actor_id=a.actor_id,
                    actor_name=a.actor.name if a.actor is not None else None,
                    action=a.action,
                    old_value=a.old_value,
                    new_value=a.new_value,
                    created_at=a.created_at,
                )
                for a in activities
            ],
        )

    def _raised_recipients(self, project: Project) -> list[Employee]:
        recipients: list[Employee] = []
        recipients.extend(self.employee_repo.list_admins_in_company(project.company_id))
        for member in self.member_repo.list_by_project(project.id):
            if member.employee is not None:
                recipients.append(member.employee)
        return recipients

    def _status_recipients(self, issue: Issue, project: Project) -> list[Employee]:
        recipients: list[Employee] = []
        recipients.extend(self.employee_repo.list_admins_in_company(project.company_id))
        if issue.reporter_id is not None:
            reporter = self.employee_repo.get_by_id(issue.reporter_id)
            if reporter is not None:
                recipients.append(reporter)
        if issue.assigned_to is not None:
            assignee = self.employee_repo.get_by_id(issue.assigned_to)
            if assignee is not None:
                recipients.append(assignee)
        return recipients

    def list_issues(
        self,
        project_id: int,
        current_user: Employee,
        *,
        status: IssueStatus | None = None,
        severity=None,
    ) -> list[IssueResponse]:
        project = self._get_scoped_project(project_id, current_user)
        rows = self.repo.list_by_project(project.id, status=status, severity=severity)
        return [self._to_response(item) for item in rows]

    def get_issue(self, issue_id: int, current_user: Employee) -> IssueDetailResponse:
        issue = self._get_scoped_issue(issue_id, current_user)
        return self._to_detail_response(issue)

    def create_issue(
        self,
        project_id: int,
        data: IssueCreate,
        current_user: Employee,
    ) -> IssueDetailResponse:
        project = self._get_scoped_project(project_id, current_user)
        self._ensure_not_archived(project)
        self._ensure_member_or_admin(project, current_user)

        if data.task_id is not None:
            task = self.task_repo.get_by_id(data.task_id)
            if task is None or task.project_id != project.id:
                raise NotFoundError(f"Task with id {data.task_id} not found in this project.")

        issue = Issue(
            project_id=project.id,
            task_id=data.task_id,
            reporter_id=current_user.id,
            assigned_to=None,
            title=data.title,
            description=data.description,
            severity=data.severity,
            status=IssueStatus.OPEN,
        )
        self.repo.add(issue)
        self.db.flush()

        self._record_activity(
            issue.id,
            current_user.id,
            IssueActivityAction.CREATED,
            old_value=None,
            new_value=f"{issue.severity.value}: {issue.title}",
        )
        self.notification_service.notify_issue_raised(
            project=project,
            actor=current_user,
            recipients=self._raised_recipients(project),
            issue_title=issue.title,
            task_id=issue.task_id,
        )

        self.db.commit()
        loaded = self.repo.get_by_id(issue.id) or issue
        return self._to_detail_response(loaded)

    def update_issue(
        self,
        issue_id: int,
        data: IssueUpdate,
        current_user: Employee,
    ) -> IssueDetailResponse:
        issue = self._get_scoped_issue(issue_id, current_user)
        project = issue.project
        self._ensure_not_archived(project)

        changes = data.model_dump(exclude_unset=True)
        if not changes:
            return self._to_detail_response(issue)

        # Admin-only fields: assigned_to, title, description, severity.
        admin_fields = [k for k in changes if k != "status"]
        if admin_fields and not current_user.is_admin:
            raise ForbiddenError("Only admins can assign issues or edit issue details.")

        # Status change permission: assignee or admin; reopening requires reporter or admin.
        if "status" in changes:
            next_status = changes["status"]
            is_reopen = issue.status in CLOSED_STATUSES and next_status not in CLOSED_STATUSES
            if is_reopen:
                if not current_user.is_admin and issue.reporter_id != current_user.id:
                    raise ForbiddenError("Only the reporter or an admin can reopen this issue.")
            else:
                if not current_user.is_admin and issue.assigned_to != current_user.id:
                    raise ForbiddenError("Only the assignee or an admin can change issue status.")

        new_assignee: Employee | None = None
        if "assigned_to" in changes and changes["assigned_to"] is not None:
            new_assignee = self.employee_repo.get_by_id(changes["assigned_to"])
            if new_assignee is None:
                raise NotFoundError(f"Employee with id {changes['assigned_to']} not found.")
            if new_assignee.is_admin:
                raise BusinessValidationError("Admin accounts cannot be assigned issues.")
            if not can_assign_employee_to_project(
                new_assignee, project
            ) and not self.member_repo.is_member(project.id, new_assignee.id):
                raise BusinessValidationError("Employee does not belong to this project's company.")

        previous_assigned_to = issue.assigned_to
        previous_assignee_name = issue.assignee.name if issue.assignee is not None else "Unassigned"
        previous_status = issue.status

        for field_name in ("title", "description", "severity", "assigned_to", "status"):
            if field_name in changes:
                setattr(issue, field_name, changes[field_name])

        if "assigned_to" in changes and issue.assigned_to != previous_assigned_to:
            if new_assignee is not None:
                self.member_repo.ensure_member(project.id, new_assignee.id)
                new_label = new_assignee.name
                self.notification_service.notify_issue_assigned(
                    project=project,
                    actor=current_user,
                    assignee=new_assignee,
                    issue_title=issue.title,
                    task_id=issue.task_id,
                )
            else:
                new_label = "Unassigned"
            self._record_activity(
                issue.id,
                current_user.id,
                IssueActivityAction.ASSIGNED,
                old_value=previous_assignee_name,
                new_value=new_label,
            )

        if "status" in changes and issue.status != previous_status:
            now = datetime.now(timezone.utc)
            if issue.status == IssueStatus.RESOLVED:
                issue.resolved_at = now
                issue.closed_at = None
                action = IssueActivityAction.STATUS_CHANGED
            elif issue.status == IssueStatus.CLOSED:
                if issue.resolved_at is None:
                    issue.resolved_at = now
                issue.closed_at = now
                action = IssueActivityAction.STATUS_CHANGED
            elif previous_status in CLOSED_STATUSES:
                issue.resolved_at = None
                issue.closed_at = None
                action = IssueActivityAction.REOPENED
            else:
                action = IssueActivityAction.STATUS_CHANGED

            self._record_activity(
                issue.id,
                current_user.id,
                action,
                old_value=previous_status.value,
                new_value=issue.status.value,
            )
            self.notification_service.notify_issue_status_changed(
                project=project,
                actor=current_user,
                recipients=self._status_recipients(issue, project),
                issue_title=issue.title,
                old_status=previous_status.value,
                new_status=issue.status.value,
                task_id=issue.task_id,
            )

        self.db.commit()
        loaded = self.repo.get_by_id(issue.id) or issue
        return self._to_detail_response(loaded)

    def reopen_issue(self, issue_id: int, current_user: Employee) -> IssueDetailResponse:
        issue = self._get_scoped_issue(issue_id, current_user)
        project = issue.project
        self._ensure_not_archived(project)

        if not current_user.is_admin and issue.reporter_id != current_user.id:
            raise ForbiddenError("Only the reporter or an admin can reopen this issue.")
        if issue.status not in CLOSED_STATUSES:
            raise ConflictError("Only Resolved or Closed issues can be reopened.")

        old_status = issue.status
        issue.status = IssueStatus.OPEN
        issue.resolved_at = None
        issue.closed_at = None

        self._record_activity(
            issue.id,
            current_user.id,
            IssueActivityAction.REOPENED,
            old_value=old_status.value,
            new_value=IssueStatus.OPEN.value,
        )
        self.notification_service.notify_issue_status_changed(
            project=project,
            actor=current_user,
            recipients=self._status_recipients(issue, project),
            issue_title=issue.title,
            old_status=old_status.value,
            new_status=IssueStatus.OPEN.value,
            task_id=issue.task_id,
        )

        self.db.commit()
        loaded = self.repo.get_by_id(issue.id) or issue
        return self._to_detail_response(loaded)

    def add_comment(
        self,
        issue_id: int,
        data: IssueCommentCreate,
        current_user: Employee,
    ) -> IssueDetailResponse:
        issue = self._get_scoped_issue(issue_id, current_user)
        project = issue.project
        self._ensure_not_archived(project)
        self._ensure_member_or_admin(project, current_user)

        comment = IssueComment(
            issue_id=issue.id,
            author_id=current_user.id,
            body=data.body,
        )
        self.db.add(comment)
        self.db.flush()

        usernames = extract_mentioned_usernames(data.body)
        mentioned = self.employee_repo.list_by_usernames_in_company(project.company_id, usernames)
        if mentioned:
            self.notification_service.notify_comment_mention(
                project=project,
                actor=current_user,
                mentioned_employees=mentioned,
                context_title=issue.title,
                task_id=issue.task_id,
            )

        preview = data.body if len(data.body) <= 80 else data.body[:77] + "..."
        self._record_activity(
            issue.id,
            current_user.id,
            IssueActivityAction.COMMENTED,
            old_value=None,
            new_value=preview,
        )

        self.db.commit()
        loaded = self.repo.get_by_id(issue.id) or issue
        return self._to_detail_response(loaded)
