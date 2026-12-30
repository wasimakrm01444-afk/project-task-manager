from datetime import date

from pydantic import BaseModel


class WorkloadTaskItem(BaseModel):
    id: int
    project_id: int
    project_name: str
    title: str
    status: str
    priority: str
    due_date: date | None = None
    is_overdue: bool = False


class WorkloadLane(BaseModel):
    employee_id: int | None
    name: str
    role: str = ""
    tasks: list[WorkloadTaskItem] = []


class WorkloadResponse(BaseModel):
    lanes: list[WorkloadLane] = []


class CalendarTaskItem(BaseModel):
    id: int
    project_id: int
    project_name: str
    title: str
    status: str
    priority: str
    assignee_name: str | None = None
    due_date: date
    is_overdue: bool = False


class CalendarResponse(BaseModel):
    month: str
    tasks: list[CalendarTaskItem] = []
