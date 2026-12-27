# These values must exactly match the PostgreSQL enum labels.
from enum import Enum


class TaskStatus(str, Enum):
    """Allowed values for a task's status."""

    TODO = "Todo"
    IN_PROGRESS = "In Progress"
    COMPLETED = "Completed"


class TaskPriority(str, Enum):
    """Allowed values for a task's priority."""

    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class TaskActivityAction(str, Enum):
    """Allowed action types recorded in task_activities."""

    CREATED = "CREATED"
    REASSIGNED = "REASSIGNED"
    STATUS_CHANGED = "STATUS_CHANGED"
