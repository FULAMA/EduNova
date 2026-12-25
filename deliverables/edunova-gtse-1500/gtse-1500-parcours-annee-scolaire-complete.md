# GTSE-1500 — Parcours année scolaire complète

**ID: GTSE-YEAR-01. Parcours synthétique non exécuté.**

| Étape | Acteurs/données | Action et validation | Preuve |
|---|---|---|---|
| 0 | ADMIN/Direction | readiness, D1 rules, timezone, roles, restore target | signoff/audit |
| 1 | Direction/coordinator | year, periods, 60 classes, options, 18 subjects/policies | activated version |
| 2 | Secretariat/reviewer | candidature, guardians, docs, duplicate review | decision/provenance |
| 3 | Secretariat/Direction | enroll/re-enroll 1500 into classes | counts + assignment history |
| 4 | HR/Direction | 80 staff, contracts, membership and assignments | approved effective dates |
| 5 | Accountant/approver | fees, USD/CDF, dues, exemptions and publish | fee snapshot/charge preview |
| 6 | Teachers/portals | timetable, accounts, notices and scoped access | access evidence |
| 7 | Teacher/parent | daily attendance online/offline and absence alert | sync receipt/communication status |
| 8 | Teachers/Direction | assessments, grading, submit/publish, missing notes | grade and policy versions |
| 9 | Cashier/accountant | installments, receipt, allocation, close/reconcile | ledger + close signature |
| 10 | Secretariat/Direction/HR | midyear transfer, teacher substitute, expire grant | temporal history/audit |
| 11 | Teacher/approver | dispute/correction after publication | old+new versions linked |
| 12 | Direction | period close and policy calculation preview | input counts/policy snapshot |
| 13 | committee/Direction | deliberation and approvals | signed outcomes/idempotent batch |
| 14 | Direction/guardians | generate/publish bulletins by audience | hashes/receipts/scoped view |
| 15 | Direction/secretariat | promote, repeat, transfer, graduate, archive | outcome counts/history |
| 16 | Accountant/Direction | reconcile finances and close year | signed exceptions/close |
| 17 | Ops/security | restore synthetic backup separately | manifest/checksum/isolation |
| 18 | authorized auditor | reconstruct admissions/payment/grade/correction/promo/revoke | actor-time-version-receipt chain |

Routine tasks must not require developer assistance. Exceptions go to named school owner. Pending/unknown is not displayed complete absent durable confirmation.
