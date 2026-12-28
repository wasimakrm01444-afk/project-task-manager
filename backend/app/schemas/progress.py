from pydantic import BaseModel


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
    in_progress: int
    todo: int
    overdue: int


class ProgressResponse(BaseModel):
    weekly: list[ProgressBucket]
    monthly: list[ProgressBucket]
    per_employee: list[EmployeeProgress]
