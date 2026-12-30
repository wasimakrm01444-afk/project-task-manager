# These values must exactly match the PostgreSQL enum labels.
from enum import Enum


class TaskStatus(str, Enum):
    """Allowed values for a task's status."""

    TODO = "Todo"
    IN_PROGRESS = "In Progress"
    REVIEW = "Review"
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


class NotificationType(str, Enum):
    """Allowed notification types stored in notifications."""

    TASK_ASSIGNED = "TASK_ASSIGNED"
    TASK_REASSIGNED = "TASK_REASSIGNED"
    TASK_STATUS_CHANGED = "TASK_STATUS_CHANGED"
    ISSUE_RAISED = "ISSUE_RAISED"
    ISSUE_ASSIGNED = "ISSUE_ASSIGNED"
    ISSUE_STATUS_CHANGED = "ISSUE_STATUS_CHANGED"
    COMMENT_MENTION = "COMMENT_MENTION"


class IssueSeverity(str, Enum):
    """Allowed severity levels for an issue."""

    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class IssueStatus(str, Enum):
    """Allowed status values for an issue."""

    OPEN = "Open"
    IN_PROGRESS = "In Progress"
    RESOLVED = "Resolved"
    CLOSED = "Closed"


class IssueActivityAction(str, Enum):
    """Allowed action types recorded in issue_activities."""

    CREATED = "CREATED"
    ASSIGNED = "ASSIGNED"
    STATUS_CHANGED = "STATUS_CHANGED"
    REOPENED = "REOPENED"
    COMMENTED = "COMMENTED"
