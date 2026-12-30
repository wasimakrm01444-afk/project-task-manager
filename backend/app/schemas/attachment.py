from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ProjectMemberCreate(BaseModel):
    employee_id: int


class ProjectMemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    employee_id: int
    name: str
    role: str
    company_id: int | None = None
    company_name: str = ""
    is_external: bool = False
    added_at: datetime


class BenchCandidateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    employee_id: int
    name: str
    role: str
    company_id: int
    company_name: str


class AttachmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    task_id: int | None = None
    task_title: str | None = None
    uploaded_by: int | None = None
    uploader_name: str | None = None
    original_filename: str
    content_type: str
    size_bytes: int
    is_image: bool
    created_at: datetime
