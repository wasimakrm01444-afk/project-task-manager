import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

HEX_COLOR_PATTERN = re.compile(r"^#[0-9a-fA-F]{6}$")


def _trim_required(value: object, field_name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be text.")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be blank.")
    return cleaned


def _normalize_hex_color(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("Brand color must be a #RRGGBB hex string.")
    cleaned = value.strip()
    if not cleaned:
        return None
    if not HEX_COLOR_PATTERN.match(cleaned):
        raise ValueError("Brand color must be a valid hex code like #1d4ed8.")
    return cleaned.lower()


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


class CompanyBrandingUpdate(BaseModel):
    brand_color: str | None = None

    @field_validator("brand_color", mode="before")
    @classmethod
    def validate_brand_color(cls, value: object) -> str | None:
        return _normalize_hex_color(value)


class CompanyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    brand_color: str | None = None
    has_logo: bool = False
    created_at: datetime
