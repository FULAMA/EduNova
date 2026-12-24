from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from src.admissions.domain.entities.admission_application import AdmissionApplication
from src.admissions.domain.entities.admission_policy import AdmissionPolicy


AdmissionField = Literal[
    "email", "phone", "post_name", "birth_date", "birth_place", "address",
    "father_name", "father_profession", "mother_name", "mother_profession",
    "guardian_name", "family_medical_history", "previous_establishment", "previous_class",
]
AdmissionMimeType = Literal["application/pdf", "image/jpeg", "image/png"]


class AdmissionCandidateData(BaseModel):
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=40)
    post_name: str | None = Field(default=None, max_length=100)
    birth_date: date | None = None
    birth_place: str | None = Field(default=None, max_length=150)
    address: str | None = Field(default=None, max_length=300)
    father_name: str | None = Field(default=None, max_length=160)
    father_profession: str | None = Field(default=None, max_length=120)
    mother_name: str | None = Field(default=None, max_length=160)
    mother_profession: str | None = Field(default=None, max_length=120)
    guardian_name: str | None = Field(default=None, max_length=160)
    family_medical_history: str | None = Field(default=None, max_length=1000)
    previous_establishment: str | None = Field(default=None, max_length=180)
    previous_class: str | None = Field(default=None, max_length=120)


class AdmissionDocumentRuleInput(BaseModel):
    category: str = Field(min_length=1, max_length=60)
    required: bool = False
    mime_types: list[AdmissionMimeType] = Field(min_length=1, max_length=3)
    max_bytes: int = Field(default=5 * 1024 * 1024, ge=1, le=5 * 1024 * 1024)


class AdmissionPolicyInput(BaseModel):
    required_fields: list[AdmissionField] = Field(default_factory=list, max_length=14)
    document_rules: list[AdmissionDocumentRuleInput] = Field(default_factory=list, max_length=30)
    allowed_year_ids: list[UUID] = Field(min_length=1, max_length=10)
    allowed_class_ids: list[UUID] = Field(min_length=1, max_length=100)
    review_days: int | None = Field(default=None, ge=1, le=3650)
    complement_days: int | None = Field(default=None, ge=1, le=3650)
    expiration_days: int | None = Field(default=None, ge=1, le=3650)


class AdmissionApplicationInput(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    candidate_data: AdmissionCandidateData = Field(default_factory=AdmissionCandidateData)
    target_year_id: UUID
    target_class_id: UUID
    target_option_id: UUID | None = None


class AdmissionApplicationUpdateInput(AdmissionApplicationInput):
    version: int = Field(ge=1)


class AdmissionVersionInput(BaseModel):
    version: int = Field(ge=1)


class AdmissionReasonInput(AdmissionVersionInput):
    reason: str = Field(min_length=1, max_length=500)


class AdmissionIdentityResolutionInput(AdmissionVersionInput):
    student_id: UUID | None = None
    confirm_new_student: bool = False
    reason: str = Field(min_length=1, max_length=500)


class AdmissionDocumentUploadInput(BaseModel):
    category: str = Field(min_length=1, max_length=60)
    title: str = Field(min_length=1, max_length=160)
    filename: str = Field(min_length=1, max_length=180)
    mime_type: AdmissionMimeType
    content_base64: str = Field(min_length=4, max_length=7_000_000)
    replaces_document_id: UUID | None = None


class AdmissionDocumentStatusInput(BaseModel):
    status: Literal["VERIFIED", "REJECTED", "REPLACEMENT_REQUESTED", "ARCHIVED"]
    reason: str | None = Field(default=None, max_length=500)


class AdmissionPolicyResponse(BaseModel):
    tenant_id: UUID
    version: int
    required_fields: tuple[str, ...]
    document_rules: tuple[dict, ...]
    allowed_year_ids: tuple[UUID, ...]
    allowed_class_ids: tuple[UUID, ...]
    review_days: int | None
    complement_days: int | None
    expiration_days: int | None
    created_by: UUID
    created_at: datetime

    @classmethod
    def from_entity(cls, policy: AdmissionPolicy) -> "AdmissionPolicyResponse":
        return cls(**policy.__dict__)


class AdmissionOptionsResponse(BaseModel):
    years: list[dict[str, UUID | str]]
    classes: list[dict[str, object]]


class AdmissionApplicationResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    first_name: str
    last_name: str
    candidate_data: dict
    target_year_id: UUID | None
    target_class_id: UUID | None
    target_option_id: UUID | None
    status: str
    created_by: UUID
    updated_by: UUID
    created_at: datetime
    updated_at: datetime
    version: int
    submitted_at: datetime | None
    review_due_at: datetime | None
    complement_due_at: datetime | None
    reviewer_id: UUID | None
    decision_by: UUID | None
    decision_at: datetime | None
    decision_reason: str | None
    policy_version: int | None
    matched_student_id: UUID | None
    create_new_confirmed_by: UUID | None
    duplicate_resolution_reason: str | None
    converted_student_id: UUID | None
    converted_enrollment_id: UUID | None
    converted_assignment_id: UUID | None
    converted_at: datetime | None

    @classmethod
    def from_entity(cls, application: AdmissionApplication) -> "AdmissionApplicationResponse":
        return cls(
            **{key: value for key, value in application.__dict__.items()
               if key != "policy_snapshot"}
        )


class AdmissionDocumentResponse(BaseModel):
    id: UUID
    application_id: UUID
    category: str
    title: str
    filename: str
    mime_type: str
    file_size: int
    sha256: str
    status: str
    verification_reason: str | None
    uploaded_by: UUID
    uploaded_at: datetime
    verified_by: UUID | None
    verified_at: datetime | None
    replaces_document_id: UUID | None


class AdmissionConversionResponse(BaseModel):
    application: AdmissionApplicationResponse
    student_id: UUID
    enrollment_id: UUID
    assignment_id: UUID
    already_converted: bool
