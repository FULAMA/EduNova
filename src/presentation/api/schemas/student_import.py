from pydantic import BaseModel, ConfigDict


class StudentImportPreviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    csv_content: str


class StudentImportRowInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    line: int
    first_name: str
    last_name: str
    email: str | None = None
    phone: str | None = None
    registration_number: str | None = None


class StudentImportCommitInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rows: list[StudentImportRowInput]


class StudentImportPotentialDuplicate(BaseModel):
    id: str
    first_name: str
    last_name: str
    registration_number: str | None = None


class StudentImportValidRow(BaseModel):
    line: int
    values: dict
    potential_duplicates: list[StudentImportPotentialDuplicate] = []


class StudentImportErrorRow(BaseModel):
    line: int
    first_name: str
    last_name: str
    errors: list[str]


class StudentImportPreviewResponse(BaseModel):
    total_lines: int
    valid_count: int
    error_count: int
    valid_rows: list[StudentImportValidRow]
    errors: list[StudentImportErrorRow]


class StudentImportCreatedRow(BaseModel):
    line: int
    student_id: str
    first_name: str
    last_name: str
    registration_number: str | None = None


class StudentImportFailedRow(BaseModel):
    line: int
    error: str


class StudentImportCommitResponse(BaseModel):
    created_count: int
    failed_count: int
    created: list[StudentImportCreatedRow]
    failed: list[StudentImportFailedRow]
