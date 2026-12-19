import re
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


_EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
_MAX_LOGO_LENGTH = 1_400_000


class SchoolProfileInput(BaseModel):
    legal_name: str = Field(min_length=1, max_length=200)
    display_name: str = Field(min_length=1, max_length=160)
    address: str | None = Field(default=None, max_length=300)
    phone: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=254)
    website: str | None = Field(default=None, max_length=255)
    logo_url: str | None = Field(default=None, max_length=_MAX_LOGO_LENGTH)

    @field_validator("*", mode="before")
    @classmethod
    def trim_strings(cls, value: object) -> object:
        return value.strip() or None if isinstance(value, str) else value

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value is not None and _EMAIL_PATTERN.fullmatch(value) is None:
            raise ValueError("Adresse e-mail invalide.")
        return value


class SchoolProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tenant_id: UUID
    legal_name: str
    display_name: str
    address: str | None
    phone: str | None
    email: str | None
    website: str | None
    logo_url: str | None


class SchoolBrandingInput(BaseModel):
    display_name: str = Field(min_length=1, max_length=160)
    platform_name: str = Field(min_length=1, max_length=80)
    logo_url: str | None = Field(default=None, max_length=_MAX_LOGO_LENGTH)
    primary_color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    accent_color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")


class SchoolBrandingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tenant_id: UUID
    display_name: str
    platform_name: str
    logo_url: str | None
    primary_color: str
    accent_color: str
