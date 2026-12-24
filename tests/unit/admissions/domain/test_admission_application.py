from datetime import datetime, timezone
from uuid import uuid4

import pytest

from src.admissions.domain.entities.admission_application import (
    AdmissionApplication,
    AdmissionApplicationStatus,
)


def application(status=AdmissionApplicationStatus.DRAFT):
    now = datetime.now(timezone.utc)
    return AdmissionApplication(
        id=uuid4(), tenant_id=uuid4(), first_name="Aline", last_name="Mbuyi",
        candidate_data={}, status=status, created_by=uuid4(), updated_by=uuid4(),
        created_at=now, updated_at=now, target_year_id=uuid4(), target_class_id=uuid4(),
    )


def test_admission_transition_requires_the_declared_state_graph_and_reason():
    draft = application()
    with pytest.raises(ValueError, match="Transition interdite"):
        draft.transition(AdmissionApplicationStatus.ACCEPTED, actor_id=uuid4(),
                         now=datetime.now(timezone.utc), reason="Décision")

    submitted = draft.transition(AdmissionApplicationStatus.SUBMITTED, actor_id=uuid4(),
                                 now=datetime.now(timezone.utc))
    reviewing = submitted.transition(AdmissionApplicationStatus.UNDER_REVIEW, actor_id=uuid4(),
                                     now=datetime.now(timezone.utc))
    incomplete = reviewing.transition(AdmissionApplicationStatus.INCOMPLETE, actor_id=uuid4(),
                                      now=datetime.now(timezone.utc), reason="Pièce manquante")
    with pytest.raises(ValueError, match="Transition interdite"):
        incomplete.transition(AdmissionApplicationStatus.ACCEPTED, actor_id=uuid4(),
                              now=datetime.now(timezone.utc), reason="Décision")

    resumed = incomplete.transition(AdmissionApplicationStatus.UNDER_REVIEW, actor_id=uuid4(),
                                    now=datetime.now(timezone.utc))
    ready = resumed.transition(AdmissionApplicationStatus.READY_FOR_DECISION, actor_id=uuid4(),
                               now=datetime.now(timezone.utc))
    with pytest.raises(ValueError, match="motif est obligatoire"):
        ready.transition(AdmissionApplicationStatus.REFUSED, actor_id=uuid4(),
                         now=datetime.now(timezone.utc))
    refused = ready.transition(AdmissionApplicationStatus.REFUSED, actor_id=uuid4(),
                               now=datetime.now(timezone.utc), reason="Dossier incomplet")
    with pytest.raises(ValueError, match="Transition interdite"):
        refused.transition(AdmissionApplicationStatus.ACCEPTED, actor_id=uuid4(),
                           now=datetime.now(timezone.utc), reason="Réouverture")


def test_expiration_is_rejected_without_a_configured_policy():
    submitted = application().transition(AdmissionApplicationStatus.SUBMITTED,
        actor_id=uuid4(), now=datetime.now(timezone.utc))
    with pytest.raises(ValueError, match="expiration.*pas activée"):
        submitted.transition(AdmissionApplicationStatus.EXPIRED, actor_id=uuid4(),
            now=datetime.now(timezone.utc), reason="Délai dépassé")
    expired = submitted.transition(AdmissionApplicationStatus.EXPIRED, actor_id=uuid4(),
        now=datetime.now(timezone.utc), reason="Délai dépassé", expiration_enabled=True)
    assert expired.status is AdmissionApplicationStatus.EXPIRED
