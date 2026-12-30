from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import IssueActivityAction, IssueSeverity, IssueStatus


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


class IssueCreate(BaseModel):
    task_id: int | None = None
    title: str = Field(max_length=200)
    description: str = ""
    severity: IssueSeverity = IssueSeverity.MEDIUM

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: object) -> str:
        return _trim_required(value, "Title")

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, value: object) -> str:
        return _trim_optional_non_null(value, "Description")


class IssueUpdate(BaseModel):
    assigned_to: int | None = None
    status: IssueStatus | None = None
    severity: IssueSeverity | None = None
    title: str | None = Field(default=None, max_length=200)
    description: str | None = None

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

    @field_validator("severity", mode="before")
    @classmethod
    def validate_severity_not_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("Severity cannot be null.")
        return value


class IssueCommentCreate(BaseModel):
    body: str = Field(max_length=2000)

    @field_validator("body", mode="before")
    @classmethod
    def validate_body(cls, value: object) -> str:
        return _trim_required(value, "Comment")


class IssueCommentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    issue_id: int
    author_id: int | None = None
    author_name: str | None = None
    body: str
    created_at: datetime


class IssueActivityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    issue_id: int
    actor_id: int | None = None
    actor_name: str | None = None
    action: IssueActivityAction
    old_value: str | None = None
    new_value: str | None = None
    created_at: datetime


class IssueResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    task_id: int | None = None
    task_title: str | None = None
    reporter_id: int | None = None
    reporter_name: str | None = None
    assigned_to: int | None = None
    assignee_name: str | None = None
    title: str
    description: str
    severity: IssueSeverity
    status: IssueStatus
    resolved_at: datetime | None = None
    closed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class IssueDetailResponse(IssueResponse):
    comments: list[IssueCommentResponse] = []
    activities: list[IssueActivityResponse] = []
