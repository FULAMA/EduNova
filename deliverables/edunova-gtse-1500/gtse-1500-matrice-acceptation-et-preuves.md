# GTSE-1500 — Matrice acceptation et preuves

**Tous les statuts initiaux: NOT_RUN.**

| ID | Critère | Type | Data/env | Evidence | Owner | Oracle |
|---|---|---|---|---|---|---|
| GTSE-AC-01 | year/policy versioned and valid | API/UAT | A+B | policy/audit snapshot | Direction | no invalid activation |
| GTSE-ADM-01 | 1500 source rows reconcile | integration/UAT | synthetic import | manifest/row results/counts | Secretariat | accepted+quarantine=source; no duplicates |
| GTSE-ACA-01 | teacher only assigned roster | security/API/E2E | 80 scopes | trace/denials/audit | Academic/security | zero foreign row/write |
| GTSE-ACA-02 | historical assignment by presence date | integration | transfer/TZ boundary | intervals/attendance rows | Direction | exact assignment or fail closed |
| GTSE-FIN-01 | payment/retry/reversal consistent | integration/accounting UAT | synthetic ledger | receipts/ledger | Finance | one op and reconcile balances |
| GTSE-FIN-02 | till closes with reconciliation | UAT | multiple cashiers | receipt/count/variance | Cash lead | all included, variance explained |
| GTSE-RH-01 | substitute scope correct | API/E2E | staff | assignment history/actor | HR | effective date and access exact |
| GTSE-PORT-01 | guardian/student only linked published data | browser E2E/security | 1650 links | HTTP/UI traces | Product/security | no draft/unlinked record |
| GTSE-MIG-01 | import resume no duplicate/quarantine | integration | synthetic files | batch hash/rows | Migration owner | reconciled, no guessed map |
| GTSE-TEN-01 | every surface isolated | adversarial security | A+B | response/file/job corpus | Security | zero foreign information/write |
| GTSE-AUD-01 | reconstruct six critical operations | audit acceptance | synthetic cases | actor/time/version/receipt | Auditor | complete, no unexplained gap |
| GTSE-OPS-01 | restore separate environment | DR drill | synthetic backup | manifest/hash/count/RTO/RPO | Ops | approved target and isolation |
| GTSE-RES-01 | crash/retry one outcome | fault injection | disposable DB | failpoint snapshots | QA/DB | no partial/double write |
| GTSE-OFF-01 | offline/reopen/account switch safe | real browser E2E | supported profiles | IndexedDB/network traces | Security/product | no leak/loss/false ACK |
| GTSE-UX-01 | accessible role task success | moderated UAT | role users/mobile | completion/error/accessibility | Product/school | pre-set threshold, no critical blocker |
| GTSE-PERF-01 | 1500/80/25 load | performance | synthetic lab | p50/p95/p99/errors/resources | Ops | preapproved numeric SLO met |
| GTSE-LEGAL-01 | local legal/accounting review | governance | signed policies | qualified opinion | Legal/Finance | signed; simulation cannot replace law |

Record run/build/seed/environment/DB schema/command/artifacts/reviewer. Component test is not browser E2E; synthetic load is not production proof. NOT_RUN is never PASS.
