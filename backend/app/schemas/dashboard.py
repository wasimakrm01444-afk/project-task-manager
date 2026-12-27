from pydantic import BaseModel


class StatusCounts(BaseModel):
    todo: int = 0
    in_progress: int = 0
    completed: int = 0


class EmployeeTaskCount(BaseModel):
    employee_id: int | None
    name: str
    task_count: int


class DashboardResponse(BaseModel):
    total_projects: int
    total_tasks: int
    status_counts: StatusCounts
    overdue_tasks: int
    tasks_per_employee: list[EmployeeTaskCount]
