# GTSE-1500 — Portails et communication

| Persona | Tasks | Scope | Guard |
|---|---|---|---|
| ADMIN | tenant setup/members/roles | school scoped | no cross tenant |
| DIRECTION | approvals/deliberation/dashboard | authorized school | no bypass versions/audit |
| SECRÉTARIAT | admissions/enrollment/docs | permitted student records | finance adjustment denied absent grant |
| PROFESSEUR | timetable/roster/attendance/grades | assigned class/subject/date | other class denied |
| ÉLÈVE | own attendance/schedule/published results | own identity | no peer/draft record |
| PARENT | linked children, balances, receipts, bulletin | verified guardian links | revoke; no grade edits |
| COMPTABLE | fees/allocation/reconcile | finance scope | unrelated HR denied |
| CAISSIER | till/payment/receipt/close | assigned till/session | no fee publish or receipt delete |
| RH | staff/contract/leave/payroll prep | employee scope | academic student data denied |

Persona names are not actual permissions; D1 mapping is mandatory.

## Portals

Parent invitation verifies tenant and child link; partial debt/payment and receipt per currency transparent. Student activation via school credential, sees only own published bulletin. Teacher mobile roster respects assignment; offline queue says pending; sync receipt confirms. Cashier confirms student, charge, currency and till. Direction dashboard shows source and freshness; stale not labeled current. Exports show school identity/logo, filters, date and currency.

## Communication

Tenant/versioned templates; recipients from verified relationships and consent/policy. Absence, due fees, convocations, announcements and bulletin publication create outbox post-commit. Provider accepted != delivered; status/unknown shown to authorized staff. Fake provider only during simulations.

## Accessibility

Keyboard/screen-reader labels, focus, contrast, understandable errors, 360/768/1280 widths. Role users test daily tasks; pending vs confirmed uses explicit words. Component rendering is not user E2E.
