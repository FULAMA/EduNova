# EduNova IAM / tenant-aware authentication architecture

## Status
This document records the first implementation slice for the tenant-aware identity journey. It is not a declaration that student/guardian self-service onboarding is complete.

## Identity model
- A users row represents one global EduNova login identity.
- An external identity is linked by provider + immutable provider subject (sub for Google), never by email alone.
- A tenant is an establishment, identified internally by an immutable UUID. A slug/public code is only a discovery locator.
- A membership binds a global user to one tenant and carries tenant-scoped status and role.
- A student record is a school-domain record, not automatically a login account.
- A guardian contact record is not proof that the contact controls an EduNova user account.

## Login state machine
1. Verify the external credential (signature, issuer, audience, expiry, nonce).
2. Resolve the global user through the already-linked external identity.
3. Resolve active memberships and active tenants server-side.
4. If an establishment locator is supplied, resolve it and verify membership.
5. If exactly one active membership exists, select it.
6. If several active memberships exist, issue a short-lived tenant-selection token and return only the user's authorized tenant choices. Do not issue an access or refresh token yet.
7. Consume the selection token once, re-check the user, tenant and membership, then issue the tenant-scoped session (or the tenant-scoped 2FA challenge).
8. Every protected request re-checks tenant and membership status. Resource queries must additionally constrain by tenant and resource ownership/scope.

## Authorization
- Authentication answers who the person is.
- Membership answers which establishment(s) the person belongs to.
- RBAC grants role capabilities within one tenant.
- ABAC/resource checks constrain access to assigned classes, students, children, finance scopes, academic year and record state.
- The frontend may hide unavailable actions but is never the authorization boundary.
- Platform operators require separately governed, audited, least-privilege support access; platform administration is not a bypass to school data.

## Student and guardian onboarding — current implementation and remaining design
The student-guardian module stores school-scoped contact/relationship records. These records are not, by themselves, proof that a contact controls an EduNova login identity. The implementation now includes a first invitation-consumption journey, but not complete self-service provisioning for every pupil:
- A school-authorized operator issues a one-time, expiring student invitation bound to tenant + student + active enrollment context.
- The student activation page consumes the token only after an already provisioned STUDENT account authenticates in the correct tenant. Consumption rechecks the same active enrollment and creates the student-user link atomically.
- A guardian invitation is bound to an active school-recorded guardian relationship and its normalized contact email. The parent must authenticate with an active PARENT membership whose account email matches that contact, then consume the one-time token. A parent cannot choose a student or relationship.
- The guardian contact email is recorded by the school; it is not independently verified merely because it exists in the school database. A verified delivery/identity channel remains necessary for production onboarding.
- The legacy administrator-only `/parent-links` operation remains a distinct, explicit school attestation that an existing PARENT account may access a student. It is not evidence of a verified guardian contact and is not automatically tied to a particular guardian relationship. Migration 077 adds before/after audit events for creation and administrative reapproval. Reapproval explicitly restores ACTIVE status and detaches any former guardian-relationship binding, so ending a separate contact relationship does not silently revoke an independently approved administrative link.
- A child without an individual email/phone still needs an assisted activation workflow and a guardian-controlled or school-managed recovery route.
- Student login for children without personal email should use a dedicated school-issued identifier (tenant locator + school matricule), not a fabricated email address. Email remains an optional recovery/contact channel, not the student's primary identity key.
- Student invitation issuance requires an active enrollment in the tenant's active academic year and stores that enrollment ID. Legacy pending invitations without this binding are revoked by migration 075. Consumption rechecks that the same enrollment is still active.
- A student must never receive access to another student's record merely by knowing a student number.
- Transfers, withdrawal, graduation, guardian-link revocation and membership suspension must revoke or re-scope affected sessions.

## Student and guardian activation — implementation status (migration 076)

- Student invitations are bound to one tenant, one student and one active enrollment in the active academic year. Activation consumes the invitation hash and creates the existing `student_user_links` relation in one `BEGIN IMMEDIATE` transaction.
- Student activation is exposed at `POST /student-account/activate`. The caller must already be authenticated with an active `STUDENT` membership in the same tenant. The same enrollment, student lifecycle, membership and tenant state are rechecked at consumption time. Replay, expiry, revocation, transfer and cross-tenant use are rejected.
- The frontend activation route is `/activate-student`; the invitation token remains in the URL fragment and is not sent to the server until the authenticated student explicitly confirms.
- Guardian account invitations are bound to an active school-recorded guardian relationship and the normalized contact email. The school issues the invitation; the parent must authenticate with an active `PARENT` membership whose account email exactly matches the school contact, then consume the one-time token. The parent cannot choose a student or relationship.
- Guardian invitations expire after 48 hours, store only SHA-256 token hashes, can be revoked, and are consumed atomically. The raw token is returned once to the authorized school operator; automatic email delivery is not yet wired.
- Ending a guardian relationship revokes its pending invitations and its associated parent portal link in the same transaction. Parent portal lookups filter to active links, so existing access tokens lose access immediately on the next request.
- Tenant and membership status are rechecked on every protected request. Suspending a membership invalidates use of an already-issued access token immediately; refresh also rechecks membership.

### Identity model blocker — no fabricated email addresses

The global `users` table currently requires a unique, non-null email, and the existing password login resolves users by email. The student activation slice above therefore links an already provisioned student login; it does not create a new email-less global user. Do not work around this with synthetic or shared email addresses.

A true student login without personal email requires a separately designed principal/credential model (school-scoped login identifier + tenant + student, independent password credential and recovery policy), then an explicit authentication-token principal type and authorization integration. The SQLite `users` table has many foreign-key dependants, so changing its email nullability is not a safe one-column migration. This remains a release gate before claiming that a child without email or phone can self-activate. Until then, schools must provision an approved existing student account or use an assisted access workflow.

## First implementation slice delivered
- Google login now follows the same multi-tenant selection contract as password login.
- A user with several active school memberships receives a tenant-selection token and authorized tenant options, with no ordinary session token issued.
- The HTTP route serializes those tenant options for the existing tenant-selection frontend.
- Final tenant selection now returns the selected tenant UUID in both standard and 2FA-pending responses.
- Added unit and HTTP contract coverage for multi-tenant Google login.

## Remaining release gates
- A first student activation flow now links an already authenticated, pre-provisioned STUDENT account. Full self-service account provisioning for pupils without email/phone remains blocked on the separate student-principal and credential model described above.
- Guardian invitation delivery is not automated; the one-time token is returned once to the school operator for controlled delivery. Add a verified delivery channel and resend/abuse controls before general production rollout.
- Unified role/permission policy coverage for all portals and resource-level ABAC.
- Cross-tenant negative tests across every route, not only identity and student/parent onboarding.
- Student portal access now rechecks active enrollment on every protected request. Membership suspension, tenant deactivation, role changes and permission changes are also evaluated from current database state on each protected request.
- Session limitation: access JWTs are currently stateless and remain valid until their 15-minute expiry, even after logout. Logout revokes the presented refresh-token JTI; refresh rotation is one-time. Therefore a previously issued access token can remain usable for at most its remaining lifetime unless a live authorization check denies the request. Immediate access-token revocation, per-device sessions, user-wide sign-out and security-event-driven session-version invalidation are not yet implemented.
- End-to-end browser verification with real linked Google account and real GIS script loading.
