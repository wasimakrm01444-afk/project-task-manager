from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import get_authenticated_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import ACCESS_TOKEN_COOKIE_NAME, ACCESS_TOKEN_EXPIRE_SECONDS
from app.models.employee import Employee
from app.schemas.auth import ChangePasswordRequest, LoginRequest
from app.schemas.employee import EmployeeResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Auth"])


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=ACCESS_TOKEN_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=get_settings().cookie_secure,
        max_age=ACCESS_TOKEN_EXPIRE_SECONDS,
        path="/",
    )


@router.post("/login", response_model=EmployeeResponse)
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> EmployeeResponse:
    employee, token = AuthService(db).login(payload)
    _set_session_cookie(response, token)
    return employee


@router.post("/logout")
def logout(response: Response) -> dict[str, str]:
    response.delete_cookie(
        key=ACCESS_TOKEN_COOKIE_NAME,
        httponly=True,
        samesite="lax",
        secure=get_settings().cookie_secure,
        path="/",
    )
    return {"detail": "Logged out."}


@router.get("/me", response_model=EmployeeResponse)
def get_me(current_user: Employee = Depends(get_authenticated_user)) -> EmployeeResponse:
    return current_user


@router.post("/change-password", response_model=EmployeeResponse)
def change_password(
    payload: ChangePasswordRequest,
    response: Response,
    current_user: Employee = Depends(get_authenticated_user),
    db: Session = Depends(get_db),
) -> EmployeeResponse:
    employee, new_token = AuthService(db).change_password(current_user, payload)
    _set_session_cookie(response, new_token)
    return employee
