from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class StudentGuardianCreateRequest(BaseModel):
    guardian_id: UUID | None = None
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    phone: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=254)
    relationship_type: str = Field(min_length=1, max_length=32)
    is_emergency_contact: bool = False
    can_pick_up: bool = False

    @model_validator(mode="after")
    def require_contact_channel(self):
        if self.guardian_id is None:
            if not self.full_name or len(self.full_name.strip()) < 2:
                raise ValueError("Le nom du responsable doit contenir au moins 2 caractères.")
            if not (self.phone and self.phone.strip()) and not self.email:
                raise ValueError("Un numéro de téléphone ou une adresse e-mail est obligatoire.")
        return self


class StudentGuardianUpdateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    phone: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=254)

    @model_validator(mode="after")
    def require_contact_channel(self):
        if not (self.phone and self.phone.strip()) and not self.email:
            raise ValueError("Un numéro de téléphone ou une adresse e-mail est obligatoire.")
        return self


class StudentGuardianResponse(BaseModel):
    relationship_id: UUID
    guardian_id: UUID
    student_id: UUID
    full_name: str
    phone: str | None
    email: str | None
    relationship_type: str
    is_emergency_contact: bool
    can_pick_up: bool
    effective_from: datetime
    effective_until: datetime | None
    status: str
