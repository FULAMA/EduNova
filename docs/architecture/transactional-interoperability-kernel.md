# EduNova — transactional interoperability kernel

## Objective

Provide a tenant-safe, durable mechanism for modules to publish and consume business events without coupling their repositories or losing events when a process stops between a business commit and notification delivery.

## Current architecture

- **Producer transaction:** the aggregate repository writes the business state, immutable history, and integration outbox row through the same SQLite connection and transaction.
- **Outbox envelope:** `event_id`, `tenant_id`, `event_type`, `schema_version`, `aggregate_type`, `aggregate_id`, `occurred_at`, canonical JSON payload, delivery state, retry count, and timestamps.
- **Consumer transaction:** a registered local consumer receives the decoded event and the same SQLite connection. Its database effects and its `(tenant_id, consumer_name, event_id)` inbox marker commit together.
- **Retry:** a failed consumer rolls back its local writes and inbox marker. The outbox row remains pending with bounded exponential retry; after the configured attempt limit it becomes `DEAD`.
- **Idempotency:** event IDs are unique in the outbox; inbox uniqueness prevents a consumer from applying the same event twice.
- **Tenant boundary:** every envelope and inbox record carries a tenant ID. The codec rejects a payload whose tenant does not match its envelope. Consumers must still scope every read/write by the event tenant.

## Delivery semantics and constraints

- Transport is **at least once**. Local database effects are effectively once per consumer because handler writes and inbox insertion share one transaction.
- Handlers must use the supplied connection and remain short-running. Network calls, email, SMS, Mobile Money, or other external side effects are prohibited inside a consumer transaction. Such effects require a second outbox/webhook adapter with its own idempotency key.
- No cross-database or distributed transaction is claimed. SQLite `BEGIN IMMEDIATE` serializes local dispatch transactions; a future PostgreSQL deployment must provide equivalent row-claim/lease semantics.
- Payload fields are versioned and immutable. New event schemas require an explicit codec and compatibility tests; consumers must not infer a new schema from old payloads.
- AI is not an event consumer authority. It may later produce recommendations, but it cannot autonomously change grades, balances, enrollment decisions, sanctions, or HR decisions.

## First vertical slice

`AddSubjectResult` now creates `academic.subject_result_added@1` and passes it to `SQLiteStudentAcademicRecordRepository.save`. The repository persists the grade change and outbox event atomically. The HTTP request no longer fails after a committed grade merely because an in-memory event handler is unavailable.

The durable dispatcher and inbox are implemented. Two vertical slices are now wired:

1. `academic.subject_result_added@1` is persisted atomically with the academic record. Its event is ready for future authorized consumers.
2. `documents.school_request_resolved@1` is persisted in the same transaction as a rejection or official-document issuance. The `secretariat.auto-completion` consumer completes the related work item and writes its history event in the same transaction as its inbox marker. The HTTP request does not wait for this consumer; a supervised dispatch run performs the hand-off and failures remain retryable.

Events without a registered consumer remain `PENDING`; this is intentional fail-visible behavior, not silent event loss.

## Planned module adapters

1. Staff invitation/leave decisions → staff activity and authorized internal notifications.
2. Published report card → parent/student portal notification projection.
3. Enrollment/transfer lifecycle → administrative history and controlled downstream projections; never automatic fees.
4. Migration Bridge → import-completed/reconciliation events after a migration batch commits.

Each adapter must define its event contract, tenant and object ownership checks, consumer name, inbox idempotency, failure policy, and end-to-end tests before activation.

## Operational work still required

- Operational metrics and health checks for queue depth, oldest pending age, retry counts, and dead-letter counts; the worker currently emits structured lifecycle/batch logs only.
- Authorized dead-letter inspection/replay with an append-only operational audit trail.
- Retention/archival policy for delivered events and inbox markers.
- Additional codecs and consumer adapters for the modules listed above.
- PostgreSQL concurrency strategy before a multi-worker or multi-instance production deployment.
