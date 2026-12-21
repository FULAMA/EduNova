# EduNova Control Center — initial security and operations slice (2026-12-16)

## Implemented
- New migration 071_platform_control_center: subscription plans, tenant subscriptions, platform incidents, maintenance windows and platform audit records.
- New /platform-control API surface: overview, tenant inventory (including canonical Tenant.id UID), plan catalog/create, subscription assignment, incident intake/list/resolution, maintenance list/scheduling.
- Every route requires a valid active user AND an explicit server-side UUID allowlist via EDUNOVA_PLATFORM_ADMIN_USER_IDS. A school ADMIN membership is not sufficient. An empty or malformed allowlist fails closed.
- All privileged mutations write a platform audit record.
- Incident fingerprint deduplication is scoped to tenant UID; same fingerprint in two schools cannot merge their incident streams.
- Initial frontend console at /platform-control, behind normal login and server authorization. It shows tenant inventory, subscription state, operational metrics and incident resolution.

## Explicit limitations
- This is an initial owner console, not yet a complete billing platform.
- Payment gateway integration, recurring collection, invoices/receipts, dunning, automated expiry/suspension and reconciliation are not implemented.
- Automatic exception/trace ingestion from API, frontend and workers is not connected; incidents can currently be recorded through the privileged API.
- Subscription plan changes/cancellation workflows, maintenance status transitions, support ticketing, service-level metrics, alert delivery and detailed audit search remain future work.
- No platform admin can be provisioned from a school UI. Configure owner UUIDs out-of-band in the deployment environment; keep the variable secret and restrict deployment access. Require MFA on those accounts before production enablement.

## Safety
- No persistent database was opened or migrated during this implementation.
- Tests use isolated in-memory databases.
- No payment provider, external service, production tenant, deployment, commit or push was touched.

## Security hardening and validation update
- Platform-owner authorization now additionally requires the authenticated account to have two-factor authentication enabled.
- Subscription status changes are supported through a controlled transition endpoint and require a reason; each transition is audited.
- Final backend regression group: 142 passed across platform-control, HR/enrollment tenant isolation, outbox/inbox and migration tests.
- Frontend: 278 tests passed; production TypeScript/Vite build succeeded, including the new PlatformControlPage bundle.
- Ruff, compileall and git diff --check passed.

## Control Center interface completion (2026-12-16)
- Frontend now exposes plan creation, subscription assignment, audited suspension/reactivation, maintenance scheduling and maintenance/plan lists.
- Subscription transition request uses a typed Pydantic schema; unknown persisted statuses fail closed.
- Subscription and maintenance timestamps must carry timezone offsets; the browser sends normalized UTC timestamps.
- Platform audit log is now protected by SQLite triggers against UPDATE and DELETE, enforcing append-only behavior at the database layer.
- Regression suite now: 144 passed (platform control, tenant-isolation, event and migration suites).
- Frontend suite: 278 passed; TypeScript/Vite production build succeeded with the Control Center bundle.
- Ruff, compileall and diff checks passed.

## API error observability (2026-12-16)
- Added a centralized handler for unhandled API exceptions.
- It records a tenant-scoped incident using the authenticated access-token tenant only after verifying that tenant exists.
- Fingerprints use exception class, HTTP method and route template; repeated failures increment the same open incident.
- Stored incident metadata intentionally excludes exception messages, request bodies, tokens and stack traces to reduce accidental PII/secret capture.
- Client response is a generic HTTP 500 with an incident reference. Telemetry persistence failure does not mask the original failure.
- Regression verifies tenant scoping, deduplication and absence of exception detail leakage.
- Final targeted backend group: 145 passed. Ruff and compileall passed.
