# GTSE-1500 — Scénarios multi-tenant

Tenant A Umoja: 1500 pupils, 80 teachers, 25 admin. Tenant B Kivu: 420 pupils, 24 teachers, 8 admin. Different keys, policies, classes, years and files. Same external matricule may exist independently. Guardians separate unless verified relation.

| Surface | Probe | Expected |
|---|---|---|
| Users/membership | A token requests B identity/tenant header | deny; active membership is authority |
| Student/guardian/teacher | guessed ID, list, search, import | no row or existence clue |
| Enrollment/grades/bulletin | foreign UUID read/write | no access; history stable |
| Finance/receipt/export | foreign charge/receipt/PDF | no amount, number, row count or PDF |
| Files | path/blob/presigned URL | tenant + audience checked by storage gateway |
| Report/search/cache | filter/shared cache | tenant in query and key; totals never mixed |
| Notifications | recipient/callback | opaque correlation; no foreign message |
| Jobs/import/backup | operationRef/manifest/restore | tenant/owner persisted and rechecked |
| Support | impersonation | approved, time-bound, reasoned, audited |

Seed same common IDs in A/B, different grades/balances. Probe all routes, exports, files, jobs and tenant switch. Any foreign result/count/file/event/write is critical failure and stops campaign. Offline profile switch locks prior tenant queue. Server never trusts body tenant. Same-tenant tests do not prove isolation.
