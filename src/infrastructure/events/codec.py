import json
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from src.academic.domain.events.subject_result_added import SubjectResultAdded
from src.academic.domain.events.subject_result_consolidated import SubjectResultConsolidated
from src.school_documents.domain.events.school_document_request_resolved import SchoolDocumentRequestResolved
from src.shared.domain.events.domain_event import DomainEvent


@dataclass(frozen=True)
class EncodedIntegrationEvent:
    event_id: str
    tenant_id: str
    event_type: str
    schema_version: int
    aggregate_type: str
    aggregate_id: str
    occurred_at: str
    payload_json: str
    correlation_id: str | None = None
    causation_id: str | None = None
    actor_id: str | None = None


_EVENT_TYPE = "academic.subject_result_added"
_CONSOLIDATED_EVENT_TYPE = "academic.subject_result_consolidated"
_SCHEMA_VERSION = 1
_DOCUMENT_REQUEST_EVENT_TYPE = "documents.school_request_resolved"


def _envelope_metadata(event: DomainEvent) -> dict[str, str | None]:
    def normalize(value: object) -> str | None:
        return str(value) if isinstance(value, UUID) else None

    return {
        "correlation_id": normalize(getattr(event, "correlation_id", None)),
        "causation_id": normalize(getattr(event, "causation_id", None)),
        "actor_id": normalize(getattr(event, "actor_id", None)),
    }


def encode_integration_event(event: DomainEvent) -> EncodedIntegrationEvent:
    if type(event) is SubjectResultAdded:
        payload = {
            "event_id": str(event.event_id),
            "occurred_at": event.occurred_at.isoformat(),
            "tenant_id": str(event.tenant_id),
            "student_id": str(event.student_id),
            "academic_period_id": str(event.academic_period_id),
            "subject_id": str(event.subject_id),
            "average": event.average,
            "coefficient": event.coefficient,
            "record_version": event.record_version,
        }
        return EncodedIntegrationEvent(
            event_id=str(event.event_id), tenant_id=str(event.tenant_id),
            event_type=_EVENT_TYPE, schema_version=_SCHEMA_VERSION,
            aggregate_type="student_academic_record",
            aggregate_id=f"{event.student_id}:{event.academic_period_id}",
            occurred_at=event.occurred_at.isoformat(),
            payload_json=json.dumps(payload, sort_keys=True, separators=(",", ":")),
            **_envelope_metadata(event),
        )
    if type(event) is SubjectResultConsolidated:
        payload = {
            "event_id": str(event.event_id),
            "occurred_at": event.occurred_at.isoformat(),
            "tenant_id": str(event.tenant_id),
            "student_id": str(event.student_id),
            "academic_period_id": str(event.academic_period_id),
            "subject_id": str(event.subject_id),
            "average": event.average,
            "coefficient": event.coefficient,
            "source_assessment_ids": [str(item) for item in event.source_assessment_ids],
            "record_version": event.record_version,
        }
        return EncodedIntegrationEvent(
            event_id=str(event.event_id), tenant_id=str(event.tenant_id),
            event_type=_CONSOLIDATED_EVENT_TYPE, schema_version=_SCHEMA_VERSION,
            aggregate_type="student_academic_record",
            aggregate_id=f"{event.student_id}:{event.academic_period_id}",
            occurred_at=event.occurred_at.isoformat(),
            payload_json=json.dumps(payload, sort_keys=True, separators=(",", ":")),
            **_envelope_metadata(event),
        )
    if type(event) is SchoolDocumentRequestResolved:
        payload = {
            "event_id": str(event.event_id),
            "occurred_at": event.occurred_at.isoformat(),
            "tenant_id": str(event.tenant_id),
            "request_id": str(event.request_id),
            "outcome": event.outcome,
            "actor_id": str(event.actor_id),
        }
        return EncodedIntegrationEvent(
            event_id=str(event.event_id), tenant_id=str(event.tenant_id),
            event_type=_DOCUMENT_REQUEST_EVENT_TYPE, schema_version=_SCHEMA_VERSION,
            aggregate_type="school_document_request", aggregate_id=str(event.request_id),
            occurred_at=event.occurred_at.isoformat(),
            payload_json=json.dumps(payload, sort_keys=True, separators=(",", ":")),
            **_envelope_metadata(event),
        )
    raise ValueError(f"Unsupported integration event: {type(event).__name__}")


def decode_integration_event(
    event_type: str,
    schema_version: int,
    tenant_id: str,
    payload_json: str,
) -> DomainEvent:
    if schema_version != _SCHEMA_VERSION:
        raise ValueError(f"Unsupported integration event schema: {event_type}@{schema_version}")
    payload = json.loads(payload_json)
    if payload.get("tenant_id") != tenant_id:
        raise ValueError("Integration event tenant does not match its outbox envelope")
    if event_type == _EVENT_TYPE:
        return SubjectResultAdded(
            event_id=UUID(payload["event_id"]),
            occurred_at=datetime.fromisoformat(payload["occurred_at"]),
            tenant_id=UUID(payload["tenant_id"]),
            student_id=UUID(payload["student_id"]),
            academic_period_id=UUID(payload["academic_period_id"]),
            subject_id=UUID(payload["subject_id"]),
            average=float(payload["average"]),
            coefficient=float(payload["coefficient"]),
            record_version=int(payload["record_version"]),
        )
    if event_type == _CONSOLIDATED_EVENT_TYPE:
        return SubjectResultConsolidated(
            event_id=UUID(payload["event_id"]),
            occurred_at=datetime.fromisoformat(payload["occurred_at"]),
            tenant_id=UUID(payload["tenant_id"]),
            student_id=UUID(payload["student_id"]),
            academic_period_id=UUID(payload["academic_period_id"]),
            subject_id=UUID(payload["subject_id"]),
            average=float(payload["average"]),
            coefficient=float(payload["coefficient"]),
            source_assessment_ids=tuple(UUID(item) for item in payload["source_assessment_ids"]),
            record_version=int(payload["record_version"]),
        )
    if event_type == _DOCUMENT_REQUEST_EVENT_TYPE:
        return SchoolDocumentRequestResolved(
            event_id=UUID(payload["event_id"]),
            occurred_at=datetime.fromisoformat(payload["occurred_at"]),
            tenant_id=UUID(payload["tenant_id"]),
            request_id=UUID(payload["request_id"]),
            outcome=str(payload["outcome"]),
            actor_id=UUID(payload["actor_id"]),
        )
    raise ValueError(f"Unsupported integration event schema: {event_type}@{schema_version}")
