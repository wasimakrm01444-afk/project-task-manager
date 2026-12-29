from pydantic import BaseModel, field_validator, model_validator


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


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str
    confirm_password: str

    @field_validator("current_password", mode="before")
    @classmethod
    def validate_current_password(cls, value: object) -> str:
        if not isinstance(value, str) or not value:
            raise ValueError("Current password cannot be blank.")
        return value

    @field_validator("new_password", mode="before")
    @classmethod
    def validate_new_password(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("New password must be text.")
        if len(value) < 8:
            raise ValueError("New password must be at least 8 characters long.")
        return value

    @field_validator("confirm_password", mode="before")
    @classmethod
    def validate_confirm_password(cls, value: object) -> str:
        if not isinstance(value, str) or not value:
            raise ValueError("Confirm password cannot be blank.")
        return value

    @model_validator(mode="after")
    def check_passwords(self) -> "ChangePasswordRequest":
        if self.new_password != self.confirm_password:
            raise ValueError("New password and confirm password do not match.")
        if self.new_password == self.current_password:
            raise ValueError("New password must be different from your current password.")
        return self
