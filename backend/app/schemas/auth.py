from pydantic import BaseModel, field_validator


class LoginRequest(BaseModel):
    username: str
    password: str

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Username must be text.")
        cleaned = value.strip().lower()
        if not cleaned:
            raise ValueError("Username cannot be blank.")
        return cleaned

    @field_validator("password", mode="before")
    @classmethod
    def validate_password(cls, value: object) -> str:
        if not isinstance(value, str) or not value:
            raise ValueError("Password cannot be blank.")
        return value
