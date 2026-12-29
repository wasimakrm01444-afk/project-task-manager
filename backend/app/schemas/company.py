from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _trim_required(value: object, field_name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be text.")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be blank.")
    return cleaned


class CompanyCreate(BaseModel):
    name: str = Field(max_length=150)

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, value: object) -> str:
        return _trim_required(value, "Company name")


class CompanyUpdate(BaseModel):
    name: str = Field(max_length=150)

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, value: object) -> str:
        return _trim_required(value, "Company name")


class CompanyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    created_at: datetime
