from dataclasses import replace
from datetime import date, datetime, timedelta
from uuid import UUID, uuid4

from src.academic.application.interfaces.academic_class_repository import AcademicClassRepository
from src.academic.application.interfaces.academic_option_repository import AcademicOptionRepository
from src.academic.application.interfaces.academic_year_repository import AcademicYearRepository
from src.academic.application.interfaces.class_option_repository import ClassOptionRepository
from src.academic.application.interfaces.student_repository import StudentRepository
from src.academic.domain.entities.academic_year import AcademicYearStatus
from src.academic.domain.entities.enrollment import Enrollment, EnrollmentStatus
from src.academic.domain.entities.student import Student
from src.academic.domain.entities.student_assignment import StudentAssignment, StudentAssignmentStatus
from src.academic.domain.entities.student_personal_details import StudentPersonalDetails
from src.admissions.application.interfaces.admission_repository import AdmissionRepository
from src.admissions.domain.entities.admission_application import (
    AdmissionApplication,
    AdmissionApplicationStatus,
)
from src.admissions.domain.entities.admission_policy import (
    ADMISSION_FIELDS,
    ADMISSION_MIME_TYPES,
    MAX_ADMISSION_DOCUMENT_BYTES,
    AdmissionPolicy,
)


class ManageAdmissions:
    def __init__(
        self,
        admissions: AdmissionRepository,
        students: StudentRepository,
        years: AcademicYearRepository,
        classes: AcademicClassRepository,
        options: AcademicOptionRepository,
        class_options: ClassOptionRepository,
    ) -> None:
        self._admissions = admissions
        self._students = students
        self._years = years
        self._classes = classes
        self._options = options
        self._class_options = class_options

    def get_policy(self, tenant_id: UUID) -> AdmissionPolicy | None:
        return self._admissions.current_policy(tenant_id)

    def admission_options(self, tenant_id: UUID) -> dict:
        policy = self._admissions.current_policy(tenant_id)
        if policy is None:
            return {"years": [], "classes": []}
        years = []
        for year_id in policy.allowed_year_ids:
            year = self._years.find_by_id(year_id, tenant_id)
            if year is not None and year.status is AcademicYearStatus.ACTIVE:
                years.append({"id": year.id, "label": year.label})
        classes = []
        for class_id in policy.allowed_class_ids:
            academic_class = self._classes.find_by_id(class_id, tenant_id)
            if academic_class is None or not academic_class.active:
                continue
            options = []
            for link in self._class_options.list_by_class(class_id, tenant_id):
                if not link.active:
                    continue
                option = self._options.find_by_id(link.academic_option_id, tenant_id)
                if option is not None and option.active:
                    options.append({"id": option.id, "name": option.name})
            classes.append({"id": academic_class.id, "name": academic_class.name, "options": options})
        return {"years": years, "classes": classes}

    def configure_policy(
        self,
        tenant_id: UUID,
        actor_id: UUID,
        *,
        required_fields: tuple[str, ...],
        document_rules: tuple[dict, ...],
        allowed_year_ids: tuple[UUID, ...],
        allowed_class_ids: tuple[UUID, ...],
        review_days: int | None,
        complement_days: int | None,
        expiration_days: int | None,
    ) -> AdmissionPolicy:
        if not allowed_year_ids or not allowed_class_ids:
            raise ValueError("Choisissez au moins une année et une classe autorisées.")
        for year_id in allowed_year_ids:
            year = self._years.find_by_id(year_id, tenant_id)
            if year is None or year.status is not AcademicYearStatus.ACTIVE:
                raise ValueError("Chaque année autorisée doit être active dans cet établissement.")
        for class_id in allowed_class_ids:
            academic_class = self._classes.find_by_id(class_id, tenant_id)
            if academic_class is None or not academic_class.active:
                raise ValueError("Chaque classe autorisée doit être active dans cet établissement.")
        current = self._admissions.current_policy(tenant_id)
        policy = AdmissionPolicy(
            tenant_id=tenant_id, version=(current.version + 1 if current else 1),
            required_fields=required_fields, document_rules=document_rules,
            allowed_year_ids=allowed_year_ids, allowed_class_ids=allowed_class_ids,
            review_days=review_days, complement_days=complement_days,
            expiration_days=expiration_days, created_by=actor_id,
            created_at=datetime.now().astimezone(),
        )
        return self._admissions.save_policy(policy)

    def create_application(
        self,
        tenant_id: UUID,
        actor_id: UUID,
        *,
        first_name: str,
        last_name: str,
        candidate_data: dict,
        target_year_id: UUID,
        target_class_id: UUID,
        target_option_id: UUID | None,
    ) -> AdmissionApplication:
        policy = self._require_policy(tenant_id)
        self._validate_target(policy, tenant_id, target_year_id, target_class_id, target_option_id)
        clean_data = self._validate_candidate_data(candidate_data)
        now = datetime.now().astimezone()
        return self._admissions.create(AdmissionApplication(
            id=uuid4(), tenant_id=tenant_id, first_name=first_name.strip(),
            last_name=last_name.strip(), candidate_data=clean_data,
            status=AdmissionApplicationStatus.DRAFT, created_by=actor_id,
            updated_by=actor_id, created_at=now, updated_at=now,
            target_year_id=target_year_id, target_class_id=target_class_id,
            target_option_id=target_option_id,
        ))

    def get_application(self, tenant_id: UUID, application_id: UUID) -> AdmissionApplication:
        return self._get(tenant_id, application_id)

    def list_applications(
        self, tenant_id: UUID, status: str | None, limit: int = 50, offset: int = 0,
    ) -> list[AdmissionApplication]:
        if status and status not in {item.value for item in AdmissionApplicationStatus}:
            raise ValueError("Filtre de statut invalide.")
        return self._admissions.list(tenant_id, status, limit, offset)

    def edit_draft(
        self, tenant_id: UUID, application_id: UUID, actor_id: UUID, expected_version: int,
        *, first_name: str, last_name: str, candidate_data: dict,
        target_year_id: UUID, target_class_id: UUID, target_option_id: UUID | None,
    ) -> AdmissionApplication:
        current = self._get(tenant_id, application_id)
        self._check_version(current, expected_version)
        policy = self._require_policy(tenant_id)
        self._validate_target(policy, tenant_id, target_year_id, target_class_id, target_option_id)
        updated = current.edit_draft(
            actor_id=actor_id, now=datetime.now().astimezone(), first_name=first_name,
            last_name=last_name, candidate_data=self._validate_candidate_data(candidate_data),
            target_year_id=target_year_id, target_class_id=target_class_id,
            target_option_id=target_option_id,
        )
        return self._admissions.save(updated, expected_version=current.version,
            action="DRAFT_UPDATED", actor_id=actor_id, from_status=current.status.value)

    def submit(self, tenant_id: UUID, application_id: UUID, actor_id: UUID,
               expected_version: int) -> AdmissionApplication:
        current = self._get(tenant_id, application_id)
        self._check_version(current, expected_version)
        policy = self._require_policy(tenant_id)
        self._validate_required_fields(current.candidate_data, policy)
        now = datetime.now().astimezone()
        updated = current.transition(
            AdmissionApplicationStatus.SUBMITTED, actor_id=actor_id, now=now,
            policy_version=policy.version, policy_snapshot=policy.as_snapshot(),
            review_due_at=now + timedelta(days=policy.review_days) if policy.review_days else None,
        )
        return self._save_transition(current, updated, actor_id, "SUBMITTED")

    def start_review(self, tenant_id: UUID, application_id: UUID, actor_id: UUID,
                     expected_version: int) -> AdmissionApplication:
        current = self._get(tenant_id, application_id)
        self._check_version(current, expected_version)
        updated = current.transition(AdmissionApplicationStatus.UNDER_REVIEW,
            actor_id=actor_id, now=datetime.now().astimezone(), reviewer_id=actor_id)
        return self._save_transition(current, updated, actor_id, "REVIEW_STARTED")

    def request_complement(self, tenant_id: UUID, application_id: UUID, actor_id: UUID,
                           expected_version: int, reason: str) -> AdmissionApplication:
        current = self._get(tenant_id, application_id)
        self._check_version(current, expected_version)
        if current.status is not AdmissionApplicationStatus.UNDER_REVIEW:
            raise ValueError("Le dossier doit être en cours d’examen pour demander un complément.")
        policy = self._require_policy(tenant_id)
        if not policy.complement_days:
            raise ValueError("Le délai de complément n’est pas configuré pour cet établissement.")
        now = datetime.now().astimezone()
        updated = current.transition(AdmissionApplicationStatus.INCOMPLETE,
            actor_id=actor_id, now=now, reason=reason,
            complement_due_at=now + timedelta(days=policy.complement_days))
        return self._save_transition(current, updated, actor_id, "COMPLEMENT_REQUESTED", reason)

    def resume_review(self, tenant_id: UUID, application_id: UUID, actor_id: UUID,
                      expected_version: int) -> AdmissionApplication:
        current = self._get(tenant_id, application_id)
        self._check_version(current, expected_version)
        updated = current.transition(AdmissionApplicationStatus.UNDER_REVIEW,
            actor_id=actor_id, now=datetime.now().astimezone(), reviewer_id=actor_id)
        return self._save_transition(current, updated, actor_id, "COMPLEMENT_RECEIVED")

    def prepare_decision(self, tenant_id: UUID, application_id: UUID, actor_id: UUID,
                         expected_version: int) -> AdmissionApplication:
        current = self._get(tenant_id, application_id)
        self._check_version(current, expected_version)
        policy = self._policy_for_application(tenant_id, current)
        self._validate_required_fields(current.candidate_data, policy)
        documents = self._admissions.list_documents(tenant_id, application_id)
        for rule in policy.document_rules:
            if rule.get("required") and not any(
                document["category"] == rule["category"] and document["status"] == "VERIFIED"
                for document in documents
            ):
                raise ValueError(f"La pièce obligatoire « {rule['category']} » doit être vérifiée.")
        updated = current.transition(AdmissionApplicationStatus.READY_FOR_DECISION,
            actor_id=actor_id, now=datetime.now().astimezone())
        return self._save_transition(current, updated, actor_id, "READY_FOR_DECISION")

    def decide(self, tenant_id: UUID, application_id: UUID, actor_id: UUID,
               expected_version: int, *, accept: bool, reason: str) -> AdmissionApplication:
        current = self._get(tenant_id, application_id)
        self._check_version(current, expected_version)
        target = AdmissionApplicationStatus.ACCEPTED if accept else AdmissionApplicationStatus.REFUSED
        updated = current.transition(target, actor_id=actor_id,
            now=datetime.now().astimezone(), reason=reason)
        return self._save_transition(current, updated, actor_id,
            "ACCEPTED" if accept else "REFUSED", reason)

    def cancel(self, tenant_id: UUID, application_id: UUID, actor_id: UUID,
               expected_version: int, reason: str) -> AdmissionApplication:
        current = self._get(tenant_id, application_id)
        self._check_version(current, expected_version)
        updated = current.transition(AdmissionApplicationStatus.CANCELLED,
            actor_id=actor_id, now=datetime.now().astimezone(), reason=reason)
        return self._save_transition(current, updated, actor_id, "CANCELLED", reason)

    def resolve_student(self, tenant_id: UUID, application_id: UUID, actor_id: UUID,
                        expected_version: int, *, student_id: UUID | None,
                        confirm_new_student: bool, reason: str) -> AdmissionApplication:
        current = self._get(tenant_id, application_id)
        self._check_version(current, expected_version)
        if student_id is not None:
            student = self._students.get_by_id_and_tenant(student_id, tenant_id)
            if student is None:
                raise LookupError("L’élève choisi n’existe pas dans cet établissement.")
            if student.first_name.casefold() != current.first_name.casefold() or student.last_name.casefold() != current.last_name.casefold():
                raise ValueError("Le nom ne correspond pas au candidat. Vérifiez l’identité avant le rapprochement.")
        if confirm_new_student:
            matches = self._students.find_potential_duplicates(tenant_id, current.first_name, current.last_name)
            if matches and not reason.strip():
                raise ValueError("Un motif est requis pour confirmer un nouvel élève malgré les homonymes.")
        updated = current.resolve_duplicate(actor_id=actor_id, now=datetime.now().astimezone(),
            matched_student_id=student_id, confirm_new_student=confirm_new_student, reason=reason)
        return self._admissions.save(updated, expected_version=current.version,
            action="IDENTITY_RESOLVED", actor_id=actor_id, from_status=current.status.value,
            reason=reason, details={"matched_student_id": str(student_id) if student_id else None,
                                    "confirmed_new_student": confirm_new_student})

    def convert(self, tenant_id: UUID, application_id: UUID, actor_id: UUID,
                expected_version: int):
        current = self._get(tenant_id, application_id)
        if current.converted_at is not None:
            return self._admissions.convert_atomically(current, None, self._unused_enrollment(current),
                                                       self._unused_assignment(current, actor_id), actor_id)
        self._check_version(current, expected_version)
        if current.status is not AdmissionApplicationStatus.ACCEPTED:
            raise ValueError("Seule une candidature acceptée peut être convertie.")
        policy = self._policy_for_application(tenant_id, current)
        self._validate_target(policy, tenant_id, current.target_year_id,
                              current.target_class_id, current.target_option_id)
        student = None
        if current.matched_student_id is None:
            if current.create_new_confirmed_by is None:
                matches = self._students.find_potential_duplicates(tenant_id, current.first_name, current.last_name)
                if matches:
                    raise ValueError("Des élèves homonymes existent. Choisissez un dossier existant ou confirmez explicitement la création.")
                current = current.resolve_duplicate(actor_id=actor_id, now=datetime.now().astimezone(),
                    matched_student_id=None, confirm_new_student=True,
                    reason="Aucun élève homonyme détecté au moment de la conversion.")
                current = self._admissions.save(current, expected_version=current.version - 1,
                    action="IDENTITY_RESOLVED", actor_id=actor_id, from_status="ACCEPTED",
                    reason=current.duplicate_resolution_reason,
                    details={"confirmed_new_student": True, "homonym_count": 0})
            details = current.candidate_data
            personal_values = {
                key: details[key] for key in (
                    "post_name", "birth_date", "birth_place", "address", "father_name",
                    "father_profession", "mother_name", "mother_profession", "guardian_name",
                    "family_medical_history",
                ) if key in details
            }
            if personal_values.get("birth_date"):
                try:
                    personal_values["birth_date"] = date.fromisoformat(personal_values["birth_date"])
                except (TypeError, ValueError) as exc:
                    raise ValueError("La date de naissance du candidat est invalide.") from exc
            personal = StudentPersonalDetails(**personal_values)
            student = Student(
                id=uuid4(), tenant_id=tenant_id, first_name=current.first_name,
                last_name=current.last_name, email=details.get("email"), phone=details.get("phone"),
                personal_details=personal,
            )
            student_id = student.id
        else:
            existing = self._students.get_by_id_and_tenant(current.matched_student_id, tenant_id)
            if existing is None or not existing.active:
                raise ValueError("L’élève rapproché est absent ou inactif dans cet établissement.")
            student_id = existing.id
        now = datetime.now().astimezone()
        enrollment = Enrollment(
            id=uuid4(), tenant_id=tenant_id, student_id=student_id,
            academic_year_id=current.target_year_id, academic_class_id=current.target_class_id,
            enrollment_date=date.today(), status=EnrollmentStatus.ACTIVE,
        )
        assignment = StudentAssignment(
            id=uuid4(), tenant_id=tenant_id, student_id=student_id,
            academic_year_id=current.target_year_id, academic_class_id=current.target_class_id,
            academic_option_id=current.target_option_id, status=StudentAssignmentStatus.ACTIVE,
            created_by=actor_id, created_at=now, updated_at=now,
        )
        return self._admissions.convert_atomically(current, student, enrollment, assignment, actor_id)

    def list_documents(self, tenant_id: UUID, application_id: UUID):
        self._get(tenant_id, application_id)
        return self._admissions.list_documents(tenant_id, application_id)

    def document_rules(self, tenant_id: UUID, application_id: UUID) -> tuple[dict, ...]:
        application = self._get(tenant_id, application_id)
        return self._policy_for_application(tenant_id, application).document_rules

    def history(self, tenant_id: UUID, application_id: UUID) -> list[dict]:
        self._get(tenant_id, application_id)
        return self._admissions.list_audit_events(tenant_id, application_id)

    def upload_document(self, tenant_id: UUID, application_id: UUID, actor_id: UUID,
                        *, category: str, title: str, filename: str,
                        mime_type: str, content: bytes, replaces_document_id: UUID | None = None):
        application = self._get(tenant_id, application_id)
        if application.status in {AdmissionApplicationStatus.REFUSED, AdmissionApplicationStatus.CANCELLED,
                                  AdmissionApplicationStatus.EXPIRED} or application.converted_at:
            raise ValueError("Les pièces de cette candidature ne peuvent plus être modifiées.")
        policy = self._policy_for_application(tenant_id, application)
        rule = next((item for item in policy.document_rules if item["category"] == category), None)
        if rule is None:
            raise ValueError("Cette catégorie de pièce n’est pas configurée pour cet établissement.")
        if mime_type not in rule["mime_types"] or mime_type not in ADMISSION_MIME_TYPES:
            raise ValueError("Le format de la pièce n’est pas autorisé par la politique de l’établissement.")
        if not content or len(content) > min(rule["max_bytes"], MAX_ADMISSION_DOCUMENT_BYTES):
            raise OverflowError("La taille du fichier dépasse la limite configurée.")
        return self._admissions.add_document(tenant_id, application_id, actor_id, {
            "category": category, "title": title.strip(), "filename": filename,
            "mime_type": mime_type, "content": content,
            "replaces_document_id": replaces_document_id,
        })

    def update_document_status(self, tenant_id: UUID, application_id: UUID, document_id: UUID,
                               actor_id: UUID, status: str, reason: str | None = None):
        self._get(tenant_id, application_id)
        return self._admissions.update_document_status(tenant_id, application_id,
            document_id, actor_id, status, reason)

    def expire_overdue(self, tenant_id: UUID, actor_id: UUID, limit: int = 100) -> int:
        now = datetime.now().astimezone()
        expired = 0
        offset = 0
        eligible = {
            AdmissionApplicationStatus.SUBMITTED,
            AdmissionApplicationStatus.UNDER_REVIEW,
            AdmissionApplicationStatus.INCOMPLETE,
            AdmissionApplicationStatus.READY_FOR_DECISION,
        }
        while True:
            batch = self._admissions.list(tenant_id, None, min(limit, 100), offset)
            if not batch:
                break
            for item in batch:
                if item.status not in eligible or item.submitted_at is None:
                    continue
                item_policy = self._policy_for_application(tenant_id, item)
                if item_policy.expiration_days is None:
                    continue
                deadline = item.complement_due_at if item.status is AdmissionApplicationStatus.INCOMPLETE else None
                deadline = deadline or item.submitted_at + timedelta(days=item_policy.expiration_days)
                if deadline > now:
                    continue
                updated = item.transition(AdmissionApplicationStatus.EXPIRED,
                    actor_id=actor_id, now=now, reason="Délai d’admission dépassé selon la politique enregistrée sur le dossier.",
                    expiration_enabled=item_policy.expiration_enabled)
                self._save_transition(item, updated, actor_id, "EXPIRED", updated.decision_reason)
                expired += 1
            offset += len(batch)
            if len(batch) < min(limit, 100):
                break
        return expired

    def _validate_target(self, policy, tenant_id, year_id, class_id, option_id) -> None:
        if year_id is None or class_id is None:
            raise ValueError("L’année et la classe visées sont obligatoires.")
        if year_id not in policy.allowed_year_ids or class_id not in policy.allowed_class_ids:
            raise ValueError("L’année ou la classe n’est pas autorisée par la politique d’admission.")
        year = self._years.find_by_id(year_id, tenant_id)
        academic_class = self._classes.find_by_id(class_id, tenant_id)
        if year is None or year.status is not AcademicYearStatus.ACTIVE:
            raise ValueError("L’année visée doit être active dans cet établissement.")
        if academic_class is None or not academic_class.active:
            raise ValueError("La classe visée doit être active dans cet établissement.")
        if option_id is not None:
            option = self._options.find_by_id(option_id, tenant_id)
            class_option = self._class_options.find_by_class_and_option(class_id, option_id, tenant_id)
            if option is None or not option.active or class_option is None or not class_option.active:
                raise ValueError("L’option visée n’est pas active pour la classe sélectionnée.")
        elif any(item.active for item in self._class_options.list_by_class(class_id, tenant_id)):
            raise ValueError("Une option est obligatoire pour cette classe.")

    @staticmethod
    def _validate_candidate_data(candidate_data: dict) -> dict:
        unknown = set(candidate_data) - ADMISSION_FIELDS
        if unknown:
            raise ValueError("La candidature contient un champ non autorisé.")
        clean: dict = {}
        for key, value in candidate_data.items():
            if value is None:
                continue
            if not isinstance(value, (str, int, float, bool)):
                raise ValueError("Les informations de candidature doivent être des valeurs simples.")
            if isinstance(value, str):
                value = value.strip()
                if not value:
                    continue
            clean[key] = value
        return clean

    @staticmethod
    def _validate_required_fields(candidate_data: dict, policy: AdmissionPolicy) -> None:
        missing = [field for field in policy.required_fields if not candidate_data.get(field)]
        if missing:
            raise ValueError("Renseignez les champs obligatoires : " + ", ".join(missing) + ".")

    def _require_policy(self, tenant_id: UUID) -> AdmissionPolicy:
        policy = self._admissions.current_policy(tenant_id)
        if policy is None:
            raise ValueError("Configurez d’abord les règles d’admission de cet établissement.")
        return policy

    def _policy_for_application(self, tenant_id: UUID, application: AdmissionApplication) -> AdmissionPolicy:
        policy = self._require_policy(tenant_id)
        if application.policy_version:
            snapshot = application.policy_snapshot or {}
            return replace(policy,
                version=application.policy_version,
                required_fields=tuple(snapshot.get("required_fields", ())),
                document_rules=tuple(snapshot.get("document_rules", ())),
                allowed_year_ids=tuple(UUID(item) for item in snapshot.get("allowed_year_ids", ())),
                allowed_class_ids=tuple(UUID(item) for item in snapshot.get("allowed_class_ids", ())),
                review_days=snapshot.get("review_days"),
                complement_days=snapshot.get("complement_days"),
                expiration_days=snapshot.get("expiration_days"))
        return policy

    def _get(self, tenant_id: UUID, application_id: UUID) -> AdmissionApplication:
        application = self._admissions.get(tenant_id, application_id)
        if application is None:
            raise LookupError("Candidature introuvable dans cet établissement.")
        return application

    @staticmethod
    def _check_version(application: AdmissionApplication, expected_version: int) -> None:
        if application.version != expected_version:
            raise ValueError("La candidature a changé. Rechargez-la avant de continuer.")

    def _save_transition(self, current, updated, actor_id, action, reason=None):
        return self._admissions.save(updated, expected_version=current.version,
            action=action, actor_id=actor_id, from_status=current.status.value,
            reason=reason)

    @staticmethod
    def _unused_enrollment(application):
        from datetime import date
        return Enrollment(uuid4(), application.tenant_id, application.converted_student_id,
            application.target_year_id, application.target_class_id, date.today())

    @staticmethod
    def _unused_assignment(application, actor_id):
        now = datetime.now().astimezone()
        return StudentAssignment(uuid4(), application.tenant_id, application.converted_student_id,
            application.target_year_id, application.target_class_id, application.target_option_id,
            StudentAssignmentStatus.ACTIVE, actor_id, now, now)
