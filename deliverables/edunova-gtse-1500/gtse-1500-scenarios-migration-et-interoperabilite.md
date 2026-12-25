# GTSE-1500 — Migration et interopérabilité

## GTSE-MIG01 sources

Synthetic CSV/Excel: 1500 pupils, guardians, 80 teachers, classes/options/subjects, current grades and balances. Manifest records file hash, source/exporter/date/encoding, row count, owner and school approval. Original is read-only in isolated staging.

## Guided import

1. Detect format/encoding/header and preview sample.
2. Map to existing fields. A custom field requires school-approved meaning, type, validation, sensitivity, owner and reporting impact.
3. Normalize dates/names/currency only with explicit rules; never infer historic effective date or FX.
4. Match approved exact keys; fuzzy match becomes review candidate, not auto merge.
5. Preview accepted/rejected/quarantined/warnings and row actions.
6. Approver confirms year/class/fee/policy mapping.
7. Commit bounded batch with stable importBatchId/row IDs and tenant audit.
8. Resume same batch after crash without duplicate; changed mapping creates a version referencing previous attempt.
9. Reconcile counts and currency balances to signed source snapshot.
10. School signs before cutover; parallel period keeps old system authoritative until decision.

Opening balance is not payment or receipt. Import a transaction only with source evidence. Duplicate matricule, wrong currency, missing date/class and conflicting balance stay quarantined. Export/import contract versioned and carries external IDs/provenance. CSV import is not a direct vendor connector.

Failures: malformed file, duplicate, same names, row repeated, source replaced after preview, crash midway, invalid date/mixed currency, resume. Acceptance: source hash and provenance, idempotent checkpoint, no guessed map/value, per-row result and reconciliation.
