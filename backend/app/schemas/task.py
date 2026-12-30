from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import TaskPriority, TaskStatus


def _trim_required(value: object, field_name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be text.")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be blank.")
    return cleaned


def _trim_optional_non_null(value: object, field_name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be text and cannot be null.")
    return value.strip()


class TaskCreate(BaseModel):
    project_id: int
    assigned_to: int | None = None
    title: str = Field(max_length=200)
    description: str = ""
    status: TaskStatus = TaskStatus.TODO
    priority: TaskPriority = TaskPriority.MEDIUM
    due_date: date | None = None

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: object) -> str:
        return _trim_required(value, "Title")

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, value: object) -> str:
        # Omitted uses default ""; explicit null is rejected with 422.
        return _trim_optional_non_null(value, "Description")


class TaskUpdate(BaseModel):
    assigned_to: int | None = None
    title: str | None = Field(default=None, max_length=200)
    description: str | None = None
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    due_date: date | None = None

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: object) -> str:
        return _trim_required(value, "Title")

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, value: object) -> str:
        return _trim_optional_non_null(value, "Description")

    @field_validator("status", mode="before")
    @classmethod
    def validate_status_not_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("Status cannot be null.")
        return value

    @field_validator("priority", mode="before")
    @classmethod
    def validate_priority_not_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("Priority cannot be null.")
        return value


class TaskMoveRequest(BaseModel):
    status: TaskStatus
    position: int | None = Field(default=None, ge=0)
    before_task_id: int | None = None
    after_task_id: int | None = None

    @model_validator(mode="after")
    def validate_single_anchor(self) -> "TaskMoveRequest":
        if self.before_task_id is not None and self.after_task_id is not None:
            raise ValueError("Provide at most one of before_task_id or after_task_id.")
        return self


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    assigned_to: int | None
    title: str
    description: str
    status: TaskStatus
    priority: TaskPriority
    position: int = 0
    due_date: date | None
    is_overdue: bool
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
