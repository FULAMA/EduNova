# EduNova — Tenant identity contract

**Status:** Adopted for the current UUID-based tenant model
**Date:** 2026-12-16

## Canonical identity

- `tenants.id` is the one canonical, immutable establishment identifier.
- Its type is UUID. It is the tenant UID in product and integration language.
- Internal persistence and existing application contracts continue to use `tenant_id`.
- `Tenant.tenant_uid` and `TenantContext.tenant_uid` are read-only aliases of the same UUID; they do not generate or store another identifier.
- The platform-owner tenant listing exposes the same value as `tenant_uid`.
- A tenant slug is a human-readable locator and may change. It must never be used as an authorization boundary or durable foreign key.

## Required isolation rules

Every school-owned resource and operation must be scoped by the canonical UUID, including:

- database reads, writes, unique constraints and foreign-key relationships;
- authenticated tenant context and membership authorization;
- audit records, background jobs, exports and generated documents;
- integration outbox envelopes, inbox deduplication and event payloads;
- imports, migration jobs, external connectors, webhooks and reconciliation records.

An identifier supplied by a client, file, connector or event payload is never trusted as tenant context. The authenticated tenant context is authoritative.

## Interoperability contract

The current outbox/inbox schema stores the canonical UUID in its `tenant_id` columns. Versioned event payloads also carry `tenant_id`; the dispatcher rejects an event when the payload tenant differs from its outbox envelope. Inbox deduplication is scoped by `(tenant_id, consumer_name, event_id)`.

External-facing contracts may label this same value `tenant_uid`. Adapters must map that field to the canonical `tenant_id` and must reject conflicting values if both names are supplied.

## Migration Bridge requirements

A source-system tenant identifier is not an EduNova tenant identifier. Each migration must explicitly bind a source namespace and source tenant key to one existing EduNova tenant UUID. Preserve the source key in migration provenance; never use a school name or slug as an implicit tenant mapping. Dry-run validation must prove that every imported row resolves to the selected target tenant before writes begin.

## Schema policy

Do not add a second `tenant_uid` column while it would duplicate `tenants.id`. The existing unique `tenants.slug` is the public establishment locator shown to users at registration and accepted at login. It is a locator only: the server resolves it to `tenants.id`, then verifies the authenticated user's active membership against that UUID before issuing tokens. Any future change to it must use a controlled, audited administrative workflow. It is never accepted as tenant authorization context by itself. Do not add a duplicate `tenant_uid` column.
