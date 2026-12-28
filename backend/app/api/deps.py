from fastapi import Cookie, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import ACCESS_TOKEN_COOKIE_NAME, decode_access_token
from app.models.employee import Employee
from app.repositories.employee_repository import EmployeeRepository


def get_current_user(
    access_token: str | None = Cookie(default=None, alias=ACCESS_TOKEN_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> Employee:
    """Require a valid signed HttpOnly session cookie for protected API routes."""
    if not access_token:
        raise UnauthorizedError("Authentication required.")

    payload = decode_access_token(access_token)
    if payload is None:
        raise UnauthorizedError("Invalid or expired session.")

    try:
        employee_id = int(payload["sub"])
    except (TypeError, ValueError) as exc:
        raise UnauthorizedError("Invalid or expired session.") from exc

    employee = EmployeeRepository(db).get_by_id(employee_id)
    if employee is None:
        raise UnauthorizedError("Invalid or expired session.")

    return employee


def require_admin(current_user: Employee = Depends(get_current_user)) -> Employee:
    """Require the signed-in user to be an admin (otherwise return 403)."""
    if not current_user.is_admin:
        raise ForbiddenError("Admin access required.")
    return current_user
