from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID


class AdmissionApplicationStatus(StrEnum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    INCOMPLETE = "INCOMPLETE"
    READY_FOR_DECISION = "READY_FOR_DECISION"
    ACCEPTED = "ACCEPTED"
    REFUSED = "REFUSED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


_TRANSITIONS: dict[AdmissionApplicationStatus, frozenset[AdmissionApplicationStatus]] = {
    AdmissionApplicationStatus.DRAFT: frozenset({
        AdmissionApplicationStatus.SUBMITTED,
        AdmissionApplicationStatus.CANCELLED,
    }),
    AdmissionApplicationStatus.SUBMITTED: frozenset({
        AdmissionApplicationStatus.UNDER_REVIEW,
        AdmissionApplicationStatus.CANCELLED,
        AdmissionApplicationStatus.EXPIRED,
    }),
    AdmissionApplicationStatus.UNDER_REVIEW: frozenset({
        AdmissionApplicationStatus.INCOMPLETE,
        AdmissionApplicationStatus.READY_FOR_DECISION,
        AdmissionApplicationStatus.CANCELLED,
        AdmissionApplicationStatus.EXPIRED,
    }),
    AdmissionApplicationStatus.INCOMPLETE: frozenset({
        AdmissionApplicationStatus.UNDER_REVIEW,
        AdmissionApplicationStatus.EXPIRED,
    }),
    AdmissionApplicationStatus.READY_FOR_DECISION: frozenset({
        AdmissionApplicationStatus.ACCEPTED,
        AdmissionApplicationStatus.REFUSED,
        AdmissionApplicationStatus.EXPIRED,
    }),
    AdmissionApplicationStatus.ACCEPTED: frozenset(),
    AdmissionApplicationStatus.REFUSED: frozenset(),
    AdmissionApplicationStatus.CANCELLED: frozenset(),
    AdmissionApplicationStatus.EXPIRED: frozenset(),
}


@dataclass(frozen=True)
class AdmissionApplication:
    id: UUID
    tenant_id: UUID
    first_name: str
    last_name: str
    candidate_data: dict[str, Any]
    status: AdmissionApplicationStatus
    created_by: UUID
    updated_by: UUID
    created_at: datetime
    updated_at: datetime
    version: int = 1
    target_year_id: UUID | None = None
    target_class_id: UUID | None = None
    target_option_id: UUID | None = None
    submitted_at: datetime | None = None
    review_due_at: datetime | None = None
    complement_due_at: datetime | None = None
    reviewer_id: UUID | None = None
    decision_by: UUID | None = None
    decision_at: datetime | None = None
    decision_reason: str | None = None
    policy_version: int | None = None
    policy_snapshot: dict[str, Any] | None = None
    matched_student_id: UUID | None = None
    create_new_confirmed_by: UUID | None = None
    duplicate_resolution_reason: str | None = None
    converted_student_id: UUID | None = None
    converted_enrollment_id: UUID | None = None
    converted_assignment_id: UUID | None = None
    converted_at: datetime | None = None

    def __post_init__(self) -> None:
        if not self.first_name.strip() or not self.last_name.strip():
            raise ValueError("Le nom et le prénom du candidat sont obligatoires.")
        if self.version < 1:
            raise ValueError("La version de candidature doit être positive.")
        if (self.target_class_id is None) != (self.target_year_id is None):
            raise ValueError("L’année et la classe visées doivent être renseignées ensemble.")
        if self.converted_at is not None and not all((
            self.converted_student_id, self.converted_enrollment_id, self.converted_assignment_id,
        )):
            raise ValueError("Une conversion doit référencer l’élève, l’inscription et l’affectation.")
        if self.converted_at is not None and self.status is not AdmissionApplicationStatus.ACCEPTED:
            raise ValueError("Seule une candidature acceptée peut être convertie.")

    def edit_draft(
        self,
        *,
        actor_id: UUID,
        now: datetime,
        first_name: str,
        last_name: str,
        candidate_data: dict[str, Any],
        target_year_id: UUID | None,
        target_class_id: UUID | None,
        target_option_id: UUID | None,
    ) -> "AdmissionApplication":
        if self.status is not AdmissionApplicationStatus.DRAFT:
            raise ValueError("Seul un brouillon peut être modifié.")
        return replace(
            self, first_name=first_name.strip(), last_name=last_name.strip(),
            candidate_data=candidate_data, target_year_id=target_year_id,
            target_class_id=target_class_id, target_option_id=target_option_id,
            updated_by=actor_id, updated_at=now, version=self.version + 1,
        )

    def transition(
        self,
        target: AdmissionApplicationStatus,
        *,
        actor_id: UUID,
        now: datetime,
        reason: str | None = None,
        reviewer_id: UUID | None = None,
        policy_version: int | None = None,
        policy_snapshot: dict[str, Any] | None = None,
        review_due_at: datetime | None = None,
        complement_due_at: datetime | None = None,
        expiration_enabled: bool = False,
    ) -> "AdmissionApplication":
        if target not in _TRANSITIONS[self.status]:
            raise ValueError(f"Transition interdite : {self.status.value} → {target.value}.")
        if target is AdmissionApplicationStatus.EXPIRED and not expiration_enabled:
            raise ValueError("L’expiration des candidatures n’est pas activée pour cet établissement.")
        clean_reason = reason.strip() if reason else None
        if target in {
            AdmissionApplicationStatus.ACCEPTED,
            AdmissionApplicationStatus.REFUSED,
            AdmissionApplicationStatus.CANCELLED,
        } and not clean_reason:
            raise ValueError("Un motif est obligatoire pour cette décision.")

        submitted_at = self.submitted_at
        if target is AdmissionApplicationStatus.SUBMITTED and submitted_at is None:
            submitted_at = now
        decision_by = self.decision_by
        decision_at = self.decision_at
        decision_reason = self.decision_reason
        if target in {AdmissionApplicationStatus.ACCEPTED, AdmissionApplicationStatus.REFUSED}:
            decision_by, decision_at, decision_reason = actor_id, now, clean_reason

        return replace(
            self, status=target, updated_by=actor_id, updated_at=now,
            submitted_at=submitted_at,
            reviewer_id=reviewer_id or self.reviewer_id,
            decision_by=decision_by, decision_at=decision_at,
            decision_reason=decision_reason,
            policy_version=policy_version if policy_version is not None else self.policy_version,
            policy_snapshot=policy_snapshot if policy_snapshot is not None else self.policy_snapshot,
            review_due_at=review_due_at if review_due_at is not None else self.review_due_at,
            complement_due_at=complement_due_at if target is AdmissionApplicationStatus.INCOMPLETE
                else (None if target is AdmissionApplicationStatus.UNDER_REVIEW else self.complement_due_at),
            version=self.version + 1,
        )

    def resolve_duplicate(
        self,
        *,
        actor_id: UUID,
        now: datetime,
        matched_student_id: UUID | None,
        confirm_new_student: bool,
        reason: str,
    ) -> "AdmissionApplication":
        if self.status not in {
            AdmissionApplicationStatus.READY_FOR_DECISION,
            AdmissionApplicationStatus.ACCEPTED,
        }:
            raise ValueError("Le rapprochement d’identité se fait sur un dossier prêt ou accepté.")
        if (matched_student_id is None) == (not confirm_new_student):
            raise ValueError("Choisissez un élève existant ou confirmez explicitement la création d’un nouvel élève.")
        clean_reason = reason.strip()
        if not clean_reason or len(clean_reason) > 500:
            raise ValueError("Un motif de rapprochement de 1 à 500 caractères est obligatoire.")
        return replace(
            self, matched_student_id=matched_student_id,
            create_new_confirmed_by=actor_id if confirm_new_student else None,
            duplicate_resolution_reason=clean_reason,
            updated_by=actor_id, updated_at=now, version=self.version + 1,
        )

    def mark_converted(
        self,
        *,
        actor_id: UUID,
        now: datetime,
        student_id: UUID,
        enrollment_id: UUID,
        assignment_id: UUID,
    ) -> "AdmissionApplication":
        if self.status is not AdmissionApplicationStatus.ACCEPTED:
            raise ValueError("Seule une candidature acceptée peut être convertie.")
        if self.converted_at is not None:
            if (
                self.converted_student_id == student_id
                and self.converted_enrollment_id == enrollment_id
                and self.converted_assignment_id == assignment_id
            ):
                return self
            raise ValueError("La candidature a déjà été convertie vers un autre dossier.")
        return replace(
            self, converted_student_id=student_id,
            converted_enrollment_id=enrollment_id,
            converted_assignment_id=assignment_id,
            converted_at=now, updated_by=actor_id, updated_at=now,
            version=self.version + 1,
        )

