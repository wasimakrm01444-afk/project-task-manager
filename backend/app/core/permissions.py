"""Centralized company access helpers (designed so Phase 2 project_members plugs in here)."""

from app.core.exceptions import ForbiddenError
from app.models.employee import Employee
from app.models.project import Project


def resolve_company_scope(
    current_user: Employee,
    requested_company_id: int | None = None,
) -> int | None:
    """Return the company_id filter to apply (None = all companies, Super Admin only)."""
    if current_user.is_super_admin:
        return requested_company_id

    if requested_company_id is not None and requested_company_id != current_user.company_id:
        raise ForbiddenError("You can only access data within your own company.")

    return current_user.company_id


def can_access_project(user: Employee, project: Project) -> bool:
    """Phase 1: Super Admin or owning company. Phase 2 extends this with project_members."""
    return user.is_super_admin or project.company_id == user.company_id


def can_access_employee(user: Employee, employee: Employee) -> bool:
    return user.is_super_admin or employee.company_id == user.company_id


def can_assign_employee_to_project(employee: Employee, project: Project) -> bool:
    """Phase 1: non-admin employees in the project's company only."""
    return (not employee.is_admin) and employee.company_id == project.company_id
