from datetime import date, datetime, timezone

from sqlalchemy.orm import Session

from app.core.dates import calculate_is_overdue, get_today_ist
from app.core.exceptions import BusinessValidationError, ForbiddenError, NotFoundError
from app.core.mailer import send_task_reminder_email
from app.core.permissions import (
    can_access_project,
    can_assign_employee_to_project,
    resolve_company_scope,
)
from app.models.employee import Employee
from app.models.enums import TaskStatus
from app.models.project import Project
from app.models.task import Task
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.project_repository import ProjectRepository
from app.repositories.task_repository import SortOrder, TaskRepository, TaskSortBy
from app.schemas.task import TaskCreate, TaskResponse, TaskUpdate
from app.services.notification_service import NotificationService


class TaskService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = TaskRepository(db)
        self.project_repo = ProjectRepository(db)
        self.employee_repo = EmployeeRepository(db)
        self.notification_service = NotificationService(db)

    def _to_response(self, task: Task, today: date | None = None) -> TaskResponse:
        return TaskResponse(
            id=task.id,
            project_id=task.project_id,
            assigned_to=task.assigned_to,
            title=task.title,
            description=task.description,
            status=task.status,
            priority=task.priority,
            due_date=task.due_date,
            is_overdue=calculate_is_overdue(task.due_date, task.status, today=today),
            completed_at=task.completed_at,
            created_at=task.created_at,
            updated_at=task.updated_at,
        )

    def _get_scoped_project(self, project_id: int, current_user: Employee | None) -> Project:
        project = self.project_repo.get_by_id(project_id)
        if project is None:
            raise NotFoundError(f"Project with id {project_id} not found.")
        if current_user is not None and not can_access_project(current_user, project):
            raise NotFoundError(f"Project with id {project_id} not found.")
        return project

    def _ensure_assignable_employee(self, employee_id: int, project: Project) -> Employee:
        employee = self.employee_repo.get_by_id(employee_id)
        if employee is None:
            raise NotFoundError(f"Employee with id {employee_id} not found.")
        if employee.is_admin:
            raise BusinessValidationError("Admin accounts cannot be assigned tasks.")
        if not can_assign_employee_to_project(employee, project):
            raise BusinessValidationError(
                "Employee does not belong to this project's company."
            )
        return employee

    def _validate_due_date_not_past(self, due_date: date | None, today: date) -> None:
        if due_date is not None and due_date < today:
            raise BusinessValidationError(
                f"Due date cannot be in the past (today in Asia/Kolkata is {today})."
            )

    def _validate_assignee_filter(self, assigned_to: int | None, unassigned: bool) -> None:
        if assigned_to is not None and unassigned:
            raise BusinessValidationError(
                "Cannot filter by both assigned_to and unassigned=true."
            )

    def _get_task_or_404(self, task_id: int, current_user: Employee | None = None) -> Task:
        task = self.repo.get_by_id(task_id)
        if task is None:
            raise NotFoundError(f"Task with id {task_id} not found.")
        if current_user is not None:
            project = self.project_repo.get_by_id(task.project_id)
            if project is None or not can_access_project(current_user, project):
                raise NotFoundError(f"Task with id {task_id} not found.")
        return task

    def list_tasks(
        self,
        *,
        current_user: Employee | None = None,
        company_id: int | None = None,
        project_id: int | None = None,
        status: TaskStatus | None = None,
        assigned_to: int | None = None,
        unassigned: bool = False,
        search: str | None = None,
        sort_by: TaskSortBy = "created_at",
        sort_order: SortOrder | None = None,
    ) -> list[TaskResponse]:
        self._validate_assignee_filter(assigned_to, unassigned)
        scoped_company_id = (
            resolve_company_scope(current_user, company_id)
            if current_user is not None
            else company_id
        )
        today = get_today_ist()
        tasks = self.repo.list_filtered(
            company_id=scoped_company_id,
            project_id=project_id,
            status=status,
            assigned_to=assigned_to,
            unassigned=unassigned,
            search=search,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        return [self._to_response(task, today=today) for task in tasks]

    def list_tasks_by_project(
        self,
        project_id: int,
        *,
        current_user: Employee | None = None,
        status: TaskStatus | None = None,
        assigned_to: int | None = None,
        unassigned: bool = False,
        search: str | None = None,
        sort_by: TaskSortBy = "created_at",
        sort_order: SortOrder | None = None,
    ) -> list[TaskResponse]:
        project = self._get_scoped_project(project_id, current_user)
        return self.list_tasks(
            current_user=current_user,
            company_id=project.company_id,
            project_id=project_id,
            status=status,
            assigned_to=assigned_to,
            unassigned=unassigned,
            search=search,
            sort_by=sort_by,
            sort_order=sort_order,
        )

    def get_task(self, task_id: int, current_user: Employee | None = None) -> TaskResponse:
        task = self._get_task_or_404(task_id, current_user)
        return self._to_response(task)

    def create_task(
        self,
        data: TaskCreate,
        current_user: Employee | None = None,
    ) -> TaskResponse:
        project = self._get_scoped_project(data.project_id, current_user)
        assignee: Employee | None = None
        if data.assigned_to is not None:
            assignee = self._ensure_assignable_employee(data.assigned_to, project)

        today = get_today_ist()
        self._validate_due_date_not_past(data.due_date, today)

        task = Task(
            project_id=data.project_id,
            assigned_to=data.assigned_to,
            title=data.title,
            description=data.description,
            status=data.status,
            priority=data.priority,
            due_date=data.due_date,
            completed_at=datetime.now(timezone.utc) if data.status == TaskStatus.COMPLETED else None,
        )
        self.repo.add(task)
        self.db.flush()  # Assigns task.id inside the same transaction for notifications.

        if assignee is not None and current_user is not None:
            self.notification_service.notify_task_assigned(
                task=task,
                project=project,
                actor=current_user,
                new_assignee=assignee,
                reassigned=False,
            )

        self.db.commit()
        self.db.refresh(task)
        return self._to_response(task, today=today)

    def update_task(
        self,
        task_id: int,
        data: TaskUpdate,
        *,
        current_user: Employee | None = None,
    ) -> TaskResponse:
        task = self._get_task_or_404(task_id, current_user)
        project = self._get_scoped_project(task.project_id, current_user)
        changes = data.model_dump(exclude_unset=True)
        today = get_today_ist()

        # Non-admin employees can only change status on tasks assigned to them.
        if current_user is not None and not current_user.is_admin:
            if task.assigned_to != current_user.id:
                raise ForbiddenError(
                    "You can only update the status of tasks assigned to you."
                )
            disallowed = [key for key in changes if key != "status"]
            if disallowed:
                raise ForbiddenError(
                    "Only admins can edit task details or assignments."
                )

        new_assignee: Employee | None = None
        if "assigned_to" in changes and changes["assigned_to"] is not None:
            new_assignee = self._ensure_assignable_employee(changes["assigned_to"], project)

        # Only reject a past due_date when it is newly set or changed.
        if "due_date" in changes and changes["due_date"] != task.due_date:
            self._validate_due_date_not_past(changes["due_date"], today)

        previous_assigned_to = task.assigned_to
        previous_status = task.status
        for field_name in ("assigned_to", "title", "description", "status", "priority", "due_date"):
            if field_name in changes:
                setattr(task, field_name, changes[field_name])

        if "status" in changes and task.status != previous_status:
            if task.status == TaskStatus.COMPLETED:
                task.completed_at = datetime.now(timezone.utc)
            elif previous_status == TaskStatus.COMPLETED:
                task.completed_at = None

        if current_user is not None:
            if (
                "assigned_to" in changes
                and task.assigned_to != previous_assigned_to
                and new_assignee is not None
            ):
                self.notification_service.notify_task_assigned(
                    task=task,
                    project=project,
                    actor=current_user,
                    new_assignee=new_assignee,
                    reassigned=(previous_assigned_to is not None),
                )

            if "status" in changes and task.status != previous_status:
                self.notification_service.notify_task_status_changed(
                    task=task,
                    project=project,
                    actor=current_user,
                    old_status=previous_status,
                    new_status=task.status,
                )

        self.db.commit()
        self.db.refresh(task)
        return self._to_response(task, today=today)

    def delete_task(self, task_id: int, current_user: Employee | None = None) -> None:
        task = self._get_task_or_404(task_id, current_user)
        self.repo.delete(task)
        self.db.commit()

    def send_overdue_reminder(
        self,
        task_id: int,
        current_user: Employee | None = None,
    ) -> dict[str, str]:
        task = self._get_task_or_404(task_id, current_user)
        today = get_today_ist()

        if not calculate_is_overdue(task.due_date, task.status, today=today):
            raise BusinessValidationError(
                "Reminders can only be sent for overdue tasks."
            )

        if task.assigned_to is None:
            raise BusinessValidationError(
                "Cannot send a reminder because this task is unassigned."
            )

        employee = self.employee_repo.get_by_id(task.assigned_to)
        if employee is None:
            raise BusinessValidationError(
                "Cannot send a reminder because the assigned employee was not found."
            )

        project = self.project_repo.get_by_id(task.project_id)
        project_name = project.name if project is not None else "Unknown project"

        # Recipient always comes from the database, never from the HTTP request.
        send_task_reminder_email(
            recipient_email=employee.email,
            recipient_name=employee.name,
            task_title=task.title,
            project_name=project_name,
            due_date=task.due_date,
        )
        return {"detail": f"Reminder email sent to {employee.name}."}
