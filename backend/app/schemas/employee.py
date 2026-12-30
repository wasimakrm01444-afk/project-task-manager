from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def _trim_required(value: object, field_name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be text.")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be blank.")
    return cleaned


class EmployeeCreate(BaseModel):
    # No is_admin / is_super_admin field here: no API can grant admin access.
    name: str = Field(max_length=120)
    username: str = Field(max_length=60)
    email: EmailStr = Field(max_length=255)
    role: str = Field(max_length=100)
    password: str = Field(min_length=8)
    company_id: int | None = None

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, value: object) -> str:
        return _trim_required(value, "Name")

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, value: object) -> str:
        cleaned = _trim_required(value, "Username").lower()
        if " " in cleaned:
            raise ValueError("Username cannot contain spaces.")
        return cleaned

    @field_validator("role", mode="before")
    @classmethod
    def validate_role(cls, value: object) -> str:
        return _trim_required(value, "Role")

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("password", mode="before")
    @classmethod
    def validate_password(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Password must be text.")
        if len(value) < 8:
            raise ValueError("Password must be at least 8 characters long.")
        return value


class EmployeeAlertRequest(BaseModel):
    message: str = Field(max_length=500)

    @field_validator("message", mode="before")
    @classmethod
    def validate_message(cls, value: object) -> str:
        cleaned = _trim_required(value, "Message")
        if len(cleaned) > 500:
            raise ValueError("Message cannot exceed 500 characters.")
        return cleaned


class EmployeeSummaryResponse(BaseModel):
    """Restricted employee view returned to non-admin users (no email or username)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    role: str


class EmployeeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_id: int
    company_name: str = ""
    company_brand_color: str | None = None
    company_has_logo: bool = False
    name: str
    username: str
    email: str
    role: str
    is_admin: bool = False
    is_super_admin: bool = False
    must_change_password: bool = False
    overdue_count: int = 0
    due_soon_count: int = 0
    created_at: datetime


class EmployeePasswordResetResponse(BaseModel):
    """Returned once after an admin resets an employee's password."""

    employee_id: int
    username: str
    name: str
    temporary_password: str
    detail: str
