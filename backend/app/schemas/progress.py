from pydantic import BaseModel

from app.schemas.dashboard import StatusCounts


class ProgressBucket(BaseModel):
    label: str
    period_start: str
    period_end: str
    created: int
    completed: int


class EmployeeProgress(BaseModel):
    employee_id: int | None
    name: str
    total: int
    completed: int
    review: int
    in_progress: int
    todo: int
    overdue: int


class ProgressResponse(BaseModel):
    weekly: list[ProgressBucket]
    monthly: list[ProgressBucket]
    status_counts: StatusCounts
    per_employee: list[EmployeeProgress]
