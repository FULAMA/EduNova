# GTSE-1500 — Grille notation produit 20 dimensions

**Protocole; aucun score actuel attribué. Poids total 100.**

Levels 0–5: 0 non conçu; 1 conçu/documenté; 2 implémenté; 3 testé reproductiblement; 4 validé métier signé; 5 exploité en conditions réelles mesurées. Each level requires prior evidence. Documentation alone max 1; no production evidence max 3.

| # | Dimension | Poids | Preuve objective | Validateur |
|---:|---|---:|---|---|
| 1 | Vision/positionnement | 3 | approved target users/value/scope | Product/CTO |
| 2 | Couverture fonctionnelle | 6 | workflows completed and accepted, not route count | School owners |
| 3 | Gestion académique | 7 | setup→attendance→grades→deliberation→bulletin→promotion | Academic director |
| 4 | Admissions/élèves | 6 | admission/re-enroll/transfer/provenance | Secretariat |
| 5 | Finance | 8 | charge, allocation, installment, receipt, reversal, close | Accountant/legal |
| 6 | RH | 5 | personnel, replacement, leave, payroll, archive | HR/legal |
| 7 | UX/UI | 6 | role task success/time/error/accessibility | Product/UAT |
| 8 | Workflows | 5 | state, approval, idempotence, recovery | CTO/QA |
| 9 | Permissions | 6 | allow/deny, least privilege, revoke | Security/school |
| 10 | Portails | 4 | verified links, publication scope, mobile | Product/security |
| 11 | Architecture | 5 | transaction and deployment evidence | CTO |
| 12 | Multi-tenancy | 7 | adversarial all-surface isolation | Security |
| 13 | Sécurité | 7 | threat/key/auth/incident/audit evidence | Security/legal |
| 14 | Intégrité données | 7 | uniqueness/snapshots/no partial or duplicate writes | DB/finance/academic |
| 15 | Fiabilité | 5 | recovery/restore/SLO evidence | Ops |
| 16 | Offline | 4 | supported queue/reopen/account switch | Security/product |
| 17 | Mobile | 3 | device matrix/accessibility/tasks | Product/QA |
| 18 | Interopérabilité | 4 | mapping/provenance/reconcile/resume | Data owner |
| 19 | Reporting | 3 | definition/source/currency/freshness | Direction/finance |
| 20 | IA | 4 | consent/tenant scope/permissioned tools/outage | AI/security/product |

Points = poids × niveau/5 only with evidence; otherwise cap at verified level. Critical tenant leak, duplicate money, lost student record, invalid restore or unsourced legal policy can force FAIL regardless of total. Evidence must include run ID, build, dataset/env, timestamp, reviewer and revalidation date. Unproven dimensions are NOT_SCORED.
