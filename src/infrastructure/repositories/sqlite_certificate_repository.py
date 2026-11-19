from uuid import UUID

from src.academic.application.interfaces.certificate_repository import CertificateRepository
from src.academic.domain.entities.certificate import (
    Certificate,
    CertificateStatus,
    CertificateType,
)
from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteCertificateRepository(CertificateRepository):
    def __init__(self, database: SQLiteDatabase):
        self._db = database

    def save(self, certificate: Certificate) -> None:
        self._db.execute(
            """INSERT OR REPLACE INTO certificates
            (id, tenant_id, student_id, certificate_type, status,
             generated_text, qr_verification_code, pdf_hash,
             generated_at, generated_by, academic_year, revoked_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                str(certificate.id), str(certificate.tenant_id),
                str(certificate.student_id), certificate.certificate_type.value,
                certificate.status.value, certificate.generated_text,
                certificate.qr_verification_code, certificate.pdf_hash,
                certificate.generated_at, str(certificate.generated_by),
                certificate.academic_year, certificate.revoked_at,
            ),
        )

    def get_by_id(self, certificate_id: UUID, tenant_id: UUID) -> Certificate | None:
        row = self._db.fetch_one(
            "SELECT * FROM certificates WHERE id = ? AND tenant_id = ?",
            (str(certificate_id), str(tenant_id)),
        )
        return self._to_entity(row) if row else None

    def get_by_qr_code(self, qr_code: str) -> Certificate | None:
        row = self._db.fetch_one(
            "SELECT * FROM certificates WHERE qr_verification_code = ?",
            (qr_code,),
        )
        return self._to_entity(row) if row else None

    def list_by_student(self, student_id: UUID, tenant_id: UUID) -> list[Certificate]:
        rows = self._db.fetch_all(
            "SELECT * FROM certificates WHERE student_id = ? AND tenant_id = ? ORDER BY generated_at DESC",
            (str(student_id), str(tenant_id)),
        )
        return [self._to_entity(r) for r in rows]

    def _to_entity(self, row) -> Certificate:
        return Certificate(
            id=UUID(row["id"]),
            tenant_id=UUID(row["tenant_id"]),
            student_id=UUID(row["student_id"]),
            certificate_type=CertificateType(row["certificate_type"]),
            status=CertificateStatus(row["status"]),
            generated_text=row["generated_text"],
            qr_verification_code=row["qr_verification_code"],
            pdf_hash=row["pdf_hash"],
            generated_at=row["generated_at"],
            generated_by=UUID(row["generated_by"]),
            academic_year=row["academic_year"],
            revoked_at=row.get("revoked_at"),
        )
