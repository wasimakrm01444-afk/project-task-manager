from fastapi import Cookie, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import ACCESS_TOKEN_COOKIE_NAME, decode_access_token
from app.models.employee import Employee
from app.repositories.employee_repository import EmployeeRepository


def get_authenticated_user(
    access_token: str | None = Cookie(default=None, alias=ACCESS_TOKEN_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> Employee:
    """Verify the signed cookie and token_version (allows must_change_password users)."""
    if not access_token:
        raise UnauthorizedError("Authentication required.")

    payload = decode_access_token(access_token)
    if payload is None:
        raise UnauthorizedError("Invalid or expired session.")

    try:
        employee_id = int(payload["sub"])
    except (TypeError, ValueError) as exc:
        raise UnauthorizedError("Invalid or expired session.") from exc

    token_version = payload.get("tv")
    if type(token_version) is not int:
        raise UnauthorizedError("Invalid or expired session.")

    employee = EmployeeRepository(db).get_by_id(employee_id)
    if employee is None or employee.token_version != token_version:
        raise UnauthorizedError("Invalid or expired session.")

    return employee


def get_current_user(
    current_user: Employee = Depends(get_authenticated_user),
) -> Employee:
    """Require an authenticated user who is not forced to change their password."""
    if current_user.must_change_password:
        raise ForbiddenError("You must change your password before continuing.")
    return current_user


def require_admin(current_user: Employee = Depends(get_current_user)) -> Employee:
    """Require the signed-in user to be an admin (otherwise return 403)."""
    if not current_user.is_admin:
        raise ForbiddenError("Admin access required.")
    return current_user


def require_super_admin(current_user: Employee = Depends(get_current_user)) -> Employee:
    """Require the signed-in user to be a Super Admin (otherwise return 403)."""
    if not current_user.is_super_admin:
        raise ForbiddenError("Super Admin access required.")
    return current_user
