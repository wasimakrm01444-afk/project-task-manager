from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _trim_required(value: object, field_name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be text.")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be blank.")
    return cleaned


class ProjectCreate(BaseModel):
    name: str = Field(max_length=150)
    description: str
    company_id: int | None = None

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, value: object) -> str:
        return _trim_required(value, "Name")

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, value: object) -> str:
        return _trim_required(value, "Description")


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=150)
    description: str | None = None

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, value: object) -> str:
        # Explicit null is rejected because projects.name is NOT NULL.
        return _trim_required(value, "Name")

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, value: object) -> str:
        return _trim_required(value, "Description")


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_id: int
    company_name: str = ""
    name: str
    description: str
    archived_at: datetime | None = None
    archived_by: int | None = None
    archived_by_name: str | None = None
    is_archived: bool = False
    total_tasks: int = 0
    completed_tasks: int = 0
    open_tasks: int = 0
    overdue_tasks: int = 0
    progress_percent: int = 0
    health: Literal["On track", "At risk", "Delayed"] = "On track"
    created_at: datetime
    updated_at: datetime
