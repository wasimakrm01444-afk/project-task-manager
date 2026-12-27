from datetime import date

from sqlalchemy.orm import Session

from app.core.dates import calculate_is_overdue, get_today_ist
from app.core.exceptions import BusinessValidationError, NotFoundError
from app.models.enums import TaskStatus
from app.models.task import Task
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.project_repository import ProjectRepository
from app.repositories.task_repository import SortOrder, TaskRepository, TaskSortBy
from app.schemas.task import TaskCreate, TaskResponse, TaskUpdate


class TaskService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = TaskRepository(db)
        self.project_repo = ProjectRepository(db)
        self.employee_repo = EmployeeRepository(db)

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
            created_at=task.created_at,
            updated_at=task.updated_at,
        )

    def _ensure_project_exists(self, project_id: int) -> None:
        if self.project_repo.get_by_id(project_id) is None:
            raise NotFoundError(f"Project with id {project_id} not found.")

    def _ensure_employee_exists(self, employee_id: int) -> None:
        if self.employee_repo.get_by_id(employee_id) is None:
            raise NotFoundError(f"Employee with id {employee_id} not found.")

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

    def _get_task_or_404(self, task_id: int) -> Task:
        task = self.repo.get_by_id(task_id)
        if task is None:
            raise NotFoundError(f"Task with id {task_id} not found.")
        return task

    def list_tasks(
        self,
        *,
        project_id: int | None = None,
        status: TaskStatus | None = None,
        assigned_to: int | None = None,
        unassigned: bool = False,
        search: str | None = None,
        sort_by: TaskSortBy = "created_at",
        sort_order: SortOrder | None = None,
    ) -> list[TaskResponse]:
        self._validate_assignee_filter(assigned_to, unassigned)
        today = get_today_ist()
        tasks = self.repo.list_filtered(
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
        status: TaskStatus | None = None,
        assigned_to: int | None = None,
        unassigned: bool = False,
        search: str | None = None,
        sort_by: TaskSortBy = "created_at",
        sort_order: SortOrder | None = None,
    ) -> list[TaskResponse]:
        self._ensure_project_exists(project_id)
        return self.list_tasks(
            project_id=project_id,
            status=status,
            assigned_to=assigned_to,
            unassigned=unassigned,
            search=search,
            sort_by=sort_by,
            sort_order=sort_order,
        )

    def get_task(self, task_id: int) -> TaskResponse:
        task = self._get_task_or_404(task_id)
        return self._to_response(task)

    def create_task(self, data: TaskCreate) -> TaskResponse:
        self._ensure_project_exists(data.project_id)
        if data.assigned_to is not None:
            self._ensure_employee_exists(data.assigned_to)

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
        )
        self.repo.add(task)
        self.db.commit()
        self.db.refresh(task)
        return self._to_response(task, today=today)

    def update_task(self, task_id: int, data: TaskUpdate) -> TaskResponse:
        task = self._get_task_or_404(task_id)
        changes = data.model_dump(exclude_unset=True)
        today = get_today_ist()

        if "assigned_to" in changes and changes["assigned_to"] is not None:
            self._ensure_employee_exists(changes["assigned_to"])

        # Only reject a past due_date when it is newly set or changed.
        if "due_date" in changes and changes["due_date"] != task.due_date:
            self._validate_due_date_not_past(changes["due_date"], today)

        for field_name in ("assigned_to", "title", "description", "status", "priority", "due_date"):
            if field_name in changes:
                setattr(task, field_name, changes[field_name])

        self.db.commit()
        self.db.refresh(task)
        return self._to_response(task, today=today)

    def delete_task(self, task_id: int) -> None:
        task = self._get_task_or_404(task_id)
        self.repo.delete(task)
        self.db.commit()
