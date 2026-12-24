import hashlib
import json
import os
from datetime import datetime
from typing import Any, List
from uuid import UUID, uuid4

from src.academic.domain.entities.enrollment import Enrollment
from src.academic.domain.entities.student import Student
from src.academic.domain.entities.student_assignment import StudentAssignment
from src.admissions.application.interfaces.admission_repository import (
    AdmissionConversionResult,
    AdmissionRepository,
)
from src.admissions.domain.entities.admission_application import (
    AdmissionApplication,
    AdmissionApplicationStatus,
)
from src.admissions.domain.entities.admission_policy import (
    MAX_ADMISSION_DOCUMENT_BYTES,
    AdmissionPolicy,
)
from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.repositories.sqlite_enrollment_repository import SQLiteEnrollmentRepository
from src.infrastructure.repositories.sqlite_student_document_repository import SQLiteStudentDocumentRepository
from src.infrastructure.repositories.sqlite_student_repository import SQLiteStudentRepository


def _date(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


class SQLiteAdmissionRepository(AdmissionRepository):
    """Tenant-scoped admission persistence, private document storage and conversion UoW."""

    def __init__(self, database: SQLiteDatabase):
        self._database = database

    @staticmethod
    def _settings(policy: AdmissionPolicy) -> dict[str, Any]:
        return {
            "required_fields": list(policy.required_fields),
            "document_rules": [dict(rule) for rule in policy.document_rules],
            "allowed_year_ids": [str(item) for item in policy.allowed_year_ids],
            "allowed_class_ids": [str(item) for item in policy.allowed_class_ids],
            "review_days": policy.review_days,
            "complement_days": policy.complement_days,
            "expiration_days": policy.expiration_days,
        }

    @staticmethod
    def _policy(row) -> AdmissionPolicy:
        data = json.loads(row["settings_json"])
        return AdmissionPolicy(
            tenant_id=UUID(row["tenant_id"]), version=int(row["version"]),
            required_fields=tuple(data.get("required_fields", ())),
            document_rules=tuple(data.get("document_rules", ())),
            allowed_year_ids=tuple(UUID(item) for item in data.get("allowed_year_ids", ())),
            allowed_class_ids=tuple(UUID(item) for item in data.get("allowed_class_ids", ())),
            review_days=data.get("review_days"), complement_days=data.get("complement_days"),
            expiration_days=data.get("expiration_days"), created_by=UUID(row["created_by"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    @staticmethod
    def _application(row) -> AdmissionApplication:
        snapshot = json.loads(row["policy_snapshot_json"]) if row["policy_snapshot_json"] else None
        return AdmissionApplication(
            id=UUID(row["id"]), tenant_id=UUID(row["tenant_id"]),
            first_name=row["first_name"], last_name=row["last_name"],
            candidate_data=json.loads(row["candidate_data_json"]),
            status=AdmissionApplicationStatus(row["status"]),
            created_by=UUID(row["created_by"]), updated_by=UUID(row["updated_by"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]), version=int(row["version"]),
            target_year_id=UUID(row["target_year_id"]) if row["target_year_id"] else None,
            target_class_id=UUID(row["target_class_id"]) if row["target_class_id"] else None,
            target_option_id=UUID(row["target_option_id"]) if row["target_option_id"] else None,
            submitted_at=_date(row["submitted_at"]), review_due_at=_date(row["review_due_at"]),
            complement_due_at=_date(row["complement_due_at"]),
            reviewer_id=UUID(row["reviewer_id"]) if row["reviewer_id"] else None,
            decision_by=UUID(row["decision_by"]) if row["decision_by"] else None,
            decision_at=_date(row["decision_at"]), decision_reason=row["decision_reason"],
            policy_version=int(row["policy_version"]) if row["policy_version"] else None,
            policy_snapshot=snapshot,
            matched_student_id=UUID(row["matched_student_id"]) if row["matched_student_id"] else None,
            create_new_confirmed_by=UUID(row["create_new_confirmed_by"]) if row["create_new_confirmed_by"] else None,
            duplicate_resolution_reason=row["duplicate_resolution_reason"],
            converted_student_id=UUID(row["converted_student_id"]) if row["converted_student_id"] else None,
            converted_enrollment_id=UUID(row["converted_enrollment_id"]) if row["converted_enrollment_id"] else None,
            converted_assignment_id=UUID(row["converted_assignment_id"]) if row["converted_assignment_id"] else None,
            converted_at=_date(row["converted_at"]),
        )

    @staticmethod
    def _document(row) -> dict[str, Any]:
        return {
            "id": UUID(row["id"]), "application_id": UUID(row["application_id"]),
            "category": row["category"], "title": row["title"],
            "filename": row["original_filename"], "mime_type": row["mime_type"],
            "file_size": int(row["file_size"]), "sha256": row["sha256"],
            "status": row["status"], "verification_reason": row["verification_reason"],
            "uploaded_by": UUID(row["uploaded_by"]),
            "uploaded_at": datetime.fromisoformat(row["uploaded_at"]),
            "verified_by": UUID(row["verified_by"]) if row["verified_by"] else None,
            "verified_at": _date(row["verified_at"]),
            "replaces_document_id": UUID(row["replaces_document_id"]) if row["replaces_document_id"] else None,
        }

    def current_policy(self, tenant_id: UUID) -> AdmissionPolicy | None:
        with self._database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM admission_policies WHERE tenant_id=? ORDER BY version DESC LIMIT 1",
                (str(tenant_id),),
            ).fetchone()
        return self._policy(row) if row else None

    def save_policy(self, policy: AdmissionPolicy) -> AdmissionPolicy:
        settings = json.dumps(self._settings(policy), sort_keys=True, ensure_ascii=False)
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                latest = connection.execute(
                    "SELECT MAX(version) AS version FROM admission_policies WHERE tenant_id=?",
                    (str(policy.tenant_id),),
                ).fetchone()["version"]
                expected = int(latest or 0) + 1
                if policy.version != expected:
                    raise ValueError("La politique a été modifiée entre-temps. Rechargez-la puis réessayez.")
                connection.execute(
                    """INSERT INTO admission_policies
                       (tenant_id,version,settings_json,created_by,created_at) VALUES (?,?,?,?,?)""",
                    (str(policy.tenant_id), policy.version, settings,
                     str(policy.created_by), policy.created_at.isoformat()),
                )
                connection.commit()
            except Exception:
                connection.rollback()
                raise
        return policy

    def create(self, application: AdmissionApplication) -> AdmissionApplication:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                self._assert_no_duplicate(connection, application)
                connection.execute(
                    """INSERT INTO admission_applications
                       (id,tenant_id,first_name,last_name,candidate_data_json,target_year_id,
                        target_class_id,target_option_id,status,created_by,updated_by,created_at,
                        updated_at,version)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (str(application.id), str(application.tenant_id), application.first_name,
                     application.last_name, json.dumps(application.candidate_data, sort_keys=True, ensure_ascii=False),
                     str(application.target_year_id), str(application.target_class_id),
                     str(application.target_option_id) if application.target_option_id else None,
                     application.status.value, str(application.created_by), str(application.updated_by),
                     application.created_at.isoformat(), application.updated_at.isoformat(), application.version),
                )
                self._audit(connection, application, application.created_by, "CREATED", None, None)
                connection.commit()
            except Exception:
                connection.rollback()
                raise
        return application

    @staticmethod
    def _assert_no_duplicate(connection, application: AdmissionApplication) -> None:
        birth_date = application.candidate_data.get("birth_date")
        if not birth_date:
            return
        rows = connection.execute(
            """SELECT id,first_name,last_name,candidate_data_json FROM admission_applications
               WHERE tenant_id=? AND target_year_id=? AND status NOT IN ('REFUSED','CANCELLED','EXPIRED')
                 AND id<>?""",
            (str(application.tenant_id), str(application.target_year_id), str(application.id)),
        ).fetchall()
        for row in rows:
            if (row["first_name"].strip().casefold() == application.first_name.strip().casefold()
                    and row["last_name"].strip().casefold() == application.last_name.strip().casefold()
                    and json.loads(row["candidate_data_json"]).get("birth_date") == birth_date):
                raise ValueError(
                    "Une candidature active existe déjà pour ce candidat, cette année et cette date de naissance. Vérifiez le dossier avant d’en créer un autre."
                )

    def get(self, tenant_id: UUID, application_id: UUID) -> AdmissionApplication | None:
        with self._database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM admission_applications WHERE tenant_id=? AND id=?",
                (str(tenant_id), str(application_id)),
            ).fetchone()
        return self._application(row) if row else None

    def list(self, tenant_id: UUID, status: str | None, limit: int, offset: int) -> list[AdmissionApplication]:
        if not 1 <= limit <= 100 or offset < 0:
            raise ValueError("Paramètres de pagination invalides.")
        with self._database.connect() as connection:
            query = "SELECT * FROM admission_applications WHERE tenant_id=?"
            params: list[Any] = [str(tenant_id)]
            if status:
                query += " AND status=?"
                params.append(status)
            # Stable ordering is required for bounded batch jobs that advance by offset.
            query += " ORDER BY created_at,id LIMIT ? OFFSET ?"
            params.extend((limit, offset))
            rows = connection.execute(query, params).fetchall()
        return [self._application(row) for row in rows]

    def list_audit_events(self, tenant_id: UUID, application_id: UUID) -> List[dict[str, Any]]:
        with self._database.connect() as connection:
            exists = connection.execute(
                "SELECT 1 FROM admission_applications WHERE tenant_id=? AND id=?",
                (str(tenant_id), str(application_id)),
            ).fetchone()
            if exists is None:
                raise LookupError("Candidature introuvable dans cet établissement.")
            rows = connection.execute(
                """SELECT id,actor_user_id,action,from_status,to_status,reason,details_json,
                          application_version,occurred_at
                   FROM admission_application_audit
                   WHERE tenant_id=? AND application_id=? ORDER BY occurred_at,id""",
                (str(tenant_id), str(application_id)),
            ).fetchall()
        return [{
            "id": row["id"], "actor_user_id": row["actor_user_id"], "action": row["action"],
            "from_status": row["from_status"], "to_status": row["to_status"],
            "reason": row["reason"], "details": json.loads(row["details_json"]),
            "application_version": row["application_version"], "occurred_at": row["occurred_at"],
        } for row in rows]

    def save(
        self, application: AdmissionApplication, *, expected_version: int,
        action: str, actor_id: UUID, from_status: str | None,
        reason: str | None = None, details: dict[str, Any] | None = None,
    ) -> AdmissionApplication:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                if action == "DRAFT_UPDATED":
                    self._assert_no_duplicate(connection, application)
                cursor = connection.execute(
                    """UPDATE admission_applications SET
                       first_name=?,last_name=?,candidate_data_json=?,target_year_id=?,target_class_id=?,
                       target_option_id=?,status=?,updated_by=?,updated_at=?,version=?,submitted_at=?,
                       review_due_at=?,complement_due_at=?,reviewer_id=?,decision_by=?,decision_at=?,
                       decision_reason=?,policy_version=?,policy_snapshot_json=?,matched_student_id=?,
                       create_new_confirmed_by=?,duplicate_resolution_reason=?
                       WHERE tenant_id=? AND id=? AND version=?""",
                    (application.first_name, application.last_name,
                     json.dumps(application.candidate_data, sort_keys=True, ensure_ascii=False),
                     str(application.target_year_id) if application.target_year_id else None,
                     str(application.target_class_id) if application.target_class_id else None,
                     str(application.target_option_id) if application.target_option_id else None,
                     application.status.value, str(application.updated_by), application.updated_at.isoformat(),
                     application.version, application.submitted_at.isoformat() if application.submitted_at else None,
                     application.review_due_at.isoformat() if application.review_due_at else None,
                     application.complement_due_at.isoformat() if application.complement_due_at else None,
                     str(application.reviewer_id) if application.reviewer_id else None,
                     str(application.decision_by) if application.decision_by else None,
                     application.decision_at.isoformat() if application.decision_at else None,
                     application.decision_reason, application.policy_version,
                     json.dumps(application.policy_snapshot, sort_keys=True, ensure_ascii=False) if application.policy_snapshot else None,
                     str(application.matched_student_id) if application.matched_student_id else None,
                     str(application.create_new_confirmed_by) if application.create_new_confirmed_by else None,
                     application.duplicate_resolution_reason,
                     str(application.tenant_id), str(application.id), expected_version),
                )
                if cursor.rowcount != 1:
                    raise ValueError("La candidature a été modifiée ou supprimée. Rechargez le dossier avant de réessayer.")
                self._audit(connection, application, actor_id, action, from_status,
                            application.status.value, reason, details)
                connection.commit()
            except Exception:
                connection.rollback()
                raise
        return application

    def list_documents(self, tenant_id: UUID, application_id: UUID) -> List[dict[str, Any]]:
        with self._database.connect() as connection:
            exists = connection.execute(
                "SELECT 1 FROM admission_applications WHERE tenant_id=? AND id=?",
                (str(tenant_id), str(application_id)),
            ).fetchone()
            if exists is None:
                raise LookupError("Candidature introuvable dans cet établissement.")
            rows = connection.execute(
                """SELECT * FROM admission_documents WHERE tenant_id=? AND application_id=?
                   ORDER BY uploaded_at,id""", (str(tenant_id), str(application_id)),
            ).fetchall()
        return [self._document(row) for row in rows]

    @staticmethod
    def _audit_document(connection, tenant_id, application_id, document_id, actor_id, action, details, now):
        connection.execute(
            """INSERT INTO admission_document_audit
               (id,tenant_id,application_id,document_id,actor_user_id,action,details_json,occurred_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (str(uuid4()), str(tenant_id), str(application_id), str(document_id), str(actor_id),
             action, json.dumps(details or {}, sort_keys=True, ensure_ascii=False), now.isoformat()),
        )

    @staticmethod
    def _audit(connection, application, actor_id, action, from_status, to_status,
               reason=None, details=None):
        connection.execute(
            """INSERT INTO admission_application_audit
               (id,tenant_id,application_id,actor_user_id,action,from_status,to_status,reason,
                details_json,application_version,occurred_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (str(uuid4()), str(application.tenant_id), str(application.id), str(actor_id), action,
             from_status, to_status, reason,
             json.dumps(details or {}, sort_keys=True, ensure_ascii=False), application.version,
             application.updated_at.isoformat()),
        )

    def add_document(self, tenant_id: UUID, application_id: UUID, actor_id: UUID,
                     payload: dict[str, Any]) -> dict[str, Any]:
        if not payload["content"] or len(payload["content"]) > MAX_ADMISSION_DOCUMENT_BYTES:
            raise OverflowError("Le fichier doit peser au maximum 5 Mo.")
        document_id = uuid4()
        now = datetime.now().astimezone()
        nonce = os.urandom(12)
        aad = f"{tenant_id}:{application_id}:{document_id}:v1".encode("ascii")
        encrypted = SQLiteStudentDocumentRepository.cipher().encrypt(nonce, payload["content"], aad)
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                app = connection.execute(
                    "SELECT status,converted_at FROM admission_applications WHERE tenant_id=? AND id=?",
                    (str(tenant_id), str(application_id)),
                ).fetchone()
                if app is None:
                    raise LookupError("Candidature introuvable dans cet établissement.")
                if app["status"] in {"REFUSED", "CANCELLED", "EXPIRED"} or app["converted_at"]:
                    raise ValueError("Les pièces de cette candidature ne peuvent plus être modifiées.")
                if payload.get("replaces_document_id"):
                    previous = connection.execute(
                        """SELECT status,category FROM admission_documents
                           WHERE tenant_id=? AND application_id=? AND id=?""",
                        (str(tenant_id), str(application_id), str(payload["replaces_document_id"])),
                    ).fetchone()
                    if previous is None or previous["status"] not in {"REJECTED", "REPLACEMENT_REQUESTED"}:
                        raise ValueError("La pièce à remplacer n’est pas en attente de remplacement.")
                    if previous["category"] != payload["category"]:
                        raise ValueError("La pièce de remplacement doit conserver la même catégorie.")
                    connection.execute(
                        """UPDATE admission_documents SET status='SUPERSEDED'
                           WHERE tenant_id=? AND application_id=? AND id=?""",
                        (str(tenant_id), str(application_id), str(payload["replaces_document_id"])),
                    )
                    self._audit_document(connection, tenant_id, application_id,
                        payload["replaces_document_id"], actor_id, "SUPERSEDED", {}, now)
                connection.execute(
                    """INSERT INTO admission_documents
                       (id,tenant_id,application_id,category,title,original_filename,mime_type,
                        file_size,sha256,content,content_nonce,encryption_key_version,status,
                        uploaded_by,uploaded_at,replaces_document_id)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,'v1','PENDING',?,?,?)""",
                    (str(document_id), str(tenant_id), str(application_id), payload["category"],
                     payload["title"], payload["filename"], payload["mime_type"], len(payload["content"]),
                     hashlib.sha256(payload["content"]).hexdigest(), encrypted, nonce,
                     str(actor_id), now.isoformat(),
                     str(payload["replaces_document_id"]) if payload.get("replaces_document_id") else None),
                )
                row = connection.execute(
                    "SELECT * FROM admission_documents WHERE tenant_id=? AND id=?",
                    (str(tenant_id), str(document_id)),
                ).fetchone()
                self._audit_document(connection, tenant_id, application_id, document_id,
                    actor_id, "UPLOADED", {"category": payload["category"],
                    "sha256": row["sha256"], "file_size": row["file_size"]}, now)
                connection.commit()
            except Exception:
                connection.rollback()
                raise
        return self._document(row)

    def get_document_content(self, tenant_id: UUID, application_id: UUID,
                             document_id: UUID, actor_id: UUID) -> tuple[dict[str, Any], bytes]:
        now = datetime.now().astimezone()
        with self._database.connect() as connection:
            row = connection.execute(
                """SELECT * FROM admission_documents WHERE tenant_id=? AND application_id=?
                   AND id=? AND status NOT IN ('SUPERSEDED','ARCHIVED')""",
                (str(tenant_id), str(application_id), str(document_id)),
            ).fetchone()
            if row is None:
                raise LookupError("Pièce introuvable dans cette candidature.")
            aad = f"{tenant_id}:{application_id}:{document_id}:{row['encryption_key_version']}".encode("ascii")
            try:
                content = SQLiteStudentDocumentRepository.cipher().decrypt(
                    bytes(row["content_nonce"]), bytes(row["content"]), aad,
                )
            except Exception as exc:
                raise RuntimeError("Déchiffrement ou intégrité de la pièce impossible.") from exc
            if hashlib.sha256(content).hexdigest() != row["sha256"]:
                raise RuntimeError("L’intégrité de la pièce ne peut pas être confirmée.")
            self._audit_document(connection, tenant_id, application_id, document_id,
                                 actor_id, "DOWNLOADED", {"filename": row["original_filename"]}, now)
        return self._document(row), content

    def update_document_status(self, tenant_id: UUID, application_id: UUID, document_id: UUID,
                               actor_id: UUID, target_status: str, reason: str | None = None) -> dict[str, Any]:
        allowed = {"VERIFIED", "REJECTED", "REPLACEMENT_REQUESTED", "ARCHIVED"}
        clean_reason = reason.strip() if reason else None
        if target_status not in allowed:
            raise ValueError("Statut de pièce invalide.")
        if target_status in {"REJECTED", "REPLACEMENT_REQUESTED"} and not clean_reason:
            raise ValueError("Un motif est obligatoire pour rejeter ou remplacer une pièce.")
        now = datetime.now().astimezone()
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                row = connection.execute(
                    """SELECT * FROM admission_documents WHERE tenant_id=? AND application_id=? AND id=?
                       AND status IN ('PENDING','REJECTED','REPLACEMENT_REQUESTED','VERIFIED')""",
                    (str(tenant_id), str(application_id), str(document_id)),
                ).fetchone()
                if row is None:
                    raise LookupError("Pièce introuvable ou déjà archivée.")
                transitions = {
                    "PENDING": {"VERIFIED", "REJECTED", "REPLACEMENT_REQUESTED", "ARCHIVED"},
                    "VERIFIED": {"REPLACEMENT_REQUESTED", "ARCHIVED"},
                    "REJECTED": {"ARCHIVED"},
                    "REPLACEMENT_REQUESTED": {"ARCHIVED"},
                }
                if target_status not in transitions[row["status"]]:
                    raise ValueError("Cette pièce ne peut pas effectuer cette transition. Déposez une nouvelle version si un remplacement a été demandé.")
                connection.execute(
                    """UPDATE admission_documents SET status=?,verification_reason=?,verified_by=?,verified_at=?
                       WHERE tenant_id=? AND application_id=? AND id=?""",
                    (target_status, clean_reason, str(actor_id) if target_status in {"VERIFIED","REJECTED"} else None,
                     now.isoformat() if target_status in {"VERIFIED","REJECTED"} else None,
                     str(tenant_id), str(application_id), str(document_id)),
                )
                self._audit_document(connection, tenant_id, application_id, document_id, actor_id,
                    target_status, {"reason": clean_reason} if clean_reason else {}, now)
                updated = connection.execute(
                    "SELECT * FROM admission_documents WHERE tenant_id=? AND id=?",
                    (str(tenant_id), str(document_id)),
                ).fetchone()
                connection.commit()
            except Exception:
                connection.rollback()
                raise
        return self._document(updated)

    def convert_atomically(self, application: AdmissionApplication, student: Student | None,
                           enrollment: Enrollment, assignment: StudentAssignment,
                           actor_id: UUID) -> AdmissionConversionResult:
        now = datetime.now().astimezone()
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                row = connection.execute(
                    "SELECT * FROM admission_applications WHERE tenant_id=? AND id=?",
                    (str(application.tenant_id), str(application.id)),
                ).fetchone()
                if row is None:
                    raise LookupError("Candidature introuvable dans cet établissement.")
                current = self._application(row)
                if current.converted_at is not None:
                    connection.commit()
                    return AdmissionConversionResult(
                        current, current.converted_student_id, current.converted_enrollment_id,
                        current.converted_assignment_id, True,
                    )
                if current.version != application.version:
                    raise ValueError("La candidature a changé. Rechargez-la avant la conversion.")
                if current.status is not AdmissionApplicationStatus.ACCEPTED:
                    raise ValueError("Seule une candidature acceptée peut être convertie.")
                if current.target_year_id is None or current.target_class_id is None:
                    raise ValueError("L’année et la classe visées sont obligatoires pour convertir la candidature.")
                student_id = current.matched_student_id
                if student_id is not None:
                    exists = connection.execute(
                        "SELECT 1 FROM students WHERE tenant_id=? AND id=?",
                        (str(current.tenant_id), str(student_id)),
                    ).fetchone()
                    if exists is None:
                        raise ValueError("L’élève rapproché n’existe plus dans cet établissement.")
                    if student is not None:
                        raise ValueError("La conversion ne peut pas créer un élève après rapprochement.")
                else:
                    if student is None or current.create_new_confirmed_by is None:
                        raise ValueError("Confirmez explicitement la création d’un nouvel élève après contrôle des doublons.")
                    if student.tenant_id != current.tenant_id:
                        raise ValueError("L’élève doit appartenir à l’établissement de la candidature.")
                    SQLiteStudentRepository.insert_student(connection, student)
                    student_id = student.id
                if enrollment.student_id != student_id or assignment.student_id != student_id:
                    raise ValueError("L’inscription et l’affectation ne correspondent pas à l’élève rapproché.")
                SQLiteEnrollmentRepository.insert_enrollment_assignment(connection, enrollment, assignment)
                updated = connection.execute(
                    """UPDATE admission_applications SET converted_student_id=?,converted_enrollment_id=?,
                       converted_assignment_id=?,converted_at=?,updated_by=?,updated_at=?,version=version+1
                       WHERE tenant_id=? AND id=? AND version=? AND status='ACCEPTED'
                         AND converted_at IS NULL""",
                    (str(student_id), str(enrollment.id), str(assignment.id), now.isoformat(),
                     str(actor_id), now.isoformat(), str(current.tenant_id),
                     str(current.id), current.version),
                )
                if updated.rowcount != 1:
                    raise ValueError("La candidature a déjà été convertie ou modifiée.")
                converted = current.mark_converted(
                    actor_id=actor_id, now=now,
                    student_id=student_id, enrollment_id=enrollment.id, assignment_id=assignment.id,
                )
                self._audit(connection, converted, actor_id, "CONVERTED", "ACCEPTED", "ACCEPTED",
                    current.duplicate_resolution_reason,
                    {"student_id": str(student_id), "enrollment_id": str(enrollment.id),
                     "assignment_id": str(assignment.id)})
                connection.commit()
                return AdmissionConversionResult(converted, student_id, enrollment.id, assignment.id, False)
            except Exception:
                connection.rollback()
                raise
