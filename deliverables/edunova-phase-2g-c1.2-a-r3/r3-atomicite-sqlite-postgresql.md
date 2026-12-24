# C1.2-A-R3 — Contrat d'atomicité SQLite/PostgreSQL

## Unités atomiques requises (cible)

**Batch initial accepté :** réservation idempotente, validation tenant/membership/permit/quota, toutes les présences, historiques initiaux, outcome, receipt et événements audit nécessaires commit ensemble. Une failure avant commit ne laisse aucune présence/receipt de commit partiel.

**Revue terminale sans écriture :** verrouillage/relecture du batch et dossier, approbateur/scopes, disposition, clôture (`REVIEW_REJECTED` ou `CLOSED_NO_CHANGE`), source `RESOLVED_NO_WRITE`, decision receipt, audit et outbox commit ensemble. Aucun update de présence.

**Correction :** correctionId/idempotence, revalidation d'approbation, expectedVersion, présence, attendance_history, receipt correction, audit, fermeture revue, source `SUPERSEDED_BY_CORRECTION` et outbox commit ensemble. Échec d'une étape = rollback complet. Toute notification est envoyée après commit via outbox, jamais dans la transaction réseau.

## Isolation et concurrency

Tenant composite dans toutes recherches/contraintes; clé unique idempotence tenant+type+empreinte. Sérialiser même batchId, correctionId, présence cible/version, reviewId et transfert/affectation affectant l'éligibilité. Deux replays concurrentes retournent un résultat unique; deux corrections sur même `expectedVersion` au plus une gagne. Aucun ACK avant commit durable et receipt relu/validé.

## Contrat cible vs preuve réelle

| Élément | Contrat | Preuve disponible dans l'audit documentaire |
|---|---|---|
| `POST /attendance/bulk` | Idempotence atomique, receipt | Route existante appelle `RecordClassAttendance`; aucune clé/receipt/reconcile dans la signature inspectée. Non démontré. |
| Enregistrements | Bulk d'un classe/date, erreurs 409 | Use case prépare toutes les entités puis `record_many`; transaction multi-table cible et historisation batch non démontrées par ce seul appel. |
| Correction | Correction versionnée avec revue liée | Route PUT et use case de correction existent; linkage batch/review/outbox et unité transactionnelle demandée non démontrés. |
| SQLite vs PostgreSQL | Résultats équivalents sous failpoints | Aucun test R3 exécuté; architecture/DDL seule ne prouve pas rollback/concurrence. |
| Outbox/audit | Co-commit avec mutation | Présence générique d'infrastructure outbox ailleurs n'établit pas l'intégration attendance. |

## Plan de preuve à exécuter ultérieurement

Moteurs jetables séparés; mêmes scénarios : panne après réservation, après chaque présence, avant receipt, audit/outbox, perte après commit, retry concurrent, révocation en concurrence, expectedVersion race, review rejet/no-op, correction commit/rollback. Capturer SQL/transactions, état avant/après et receipts; aucune base persistante. Vérifier invariants de zéro écriture partielle et absence de faux ACK sur chaque moteur. Tests DB-T01/T02 et API-Txx sont planifiés, non exécutés. B-14 reste bloquant.
