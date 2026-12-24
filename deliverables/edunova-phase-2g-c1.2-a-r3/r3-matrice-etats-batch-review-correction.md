# C1.2-A-R3 — Machines à états canoniques proposées

## Axes indépendants

État du batch (intention métier), état de la tentative HTTP, état de revue, état de correction, autorité serveur et état cryptographique local ne sont jamais fusionnés. Les états ci-dessous sont une proposition contractuelle.

## Batch

| État | Transition et garde | Terminal / effet |
|---|---|---|
| `PENDING` | Préflight+lease → `SYNCING` | Batch local durable, jamais dispatché. |
| `SYNCING` | Réponse déterminée → `ACKNOWLEDGED`, `RETRYABLE`, `AUTH_REQUIRED`, `NEEDS_REVIEW` ou `FAILED_PERMANENT` | Toujours même batchId/hash. |
| `RETRYABLE` | Réconciliation obligatoire si issue inconnue; échéance + budget valide → `SYNCING` | Pas de nouvelle clé. |
| `RETRYABLE_PAUSED` | Budget auto épuisé ou Retry-After dépasse la fenêtre; reprise manuelle bornée | Même owner/tenant/partition/hash; pas de mutation métier. |
| `AUTH_REQUIRED` | Réauthentification du même owner et tenant, puis reprise/réconciliation | Autre compte ne peut ni lire ni envoyer. |
| `NEEDS_REVIEW` | Issue métier, révocation, ambiguïté; crée un reviewId | Le batch original n'est pas ACK. |
| `ACKNOWLEDGED` | Seulement commit exact + receipt vérifié et durable localement | Terminal, reçu batch. |
| `RESOLVED_NO_WRITE` | `REVIEW_REJECTED` ou no-change clôturé atomiquement | Terminal, décision distincte; jamais ACK. |
| `SUPERSEDED_BY_CORRECTION` | Correction liée commitée atomiquement | Terminal; receipt correction distinct. |
| `FAILED_PERMANENT` | Payload/commande définitivement invalide | Terminal; une nouvelle commande explicite, jamais auto. |

## Tentative

`RESERVED` (ne compte pas) → `DISPATCHED` (persisté juste avant fetch; compte) → `RESULT_RECEIVED` ou `OUTCOME_UNKNOWN`. Erreur locale prouvée avant fetch : `CANCELLED_PRE_DISPATCH`, coût zéro. Timeout après dispatch : tentative consommée et reconcile obligatoire. `attemptId` identifie la livraison, pas le batch. Concurrence locale par lease et concurrence serveur par contrainte unique/transaction.

## Revue

`OPEN` → `UNDER_REVIEW` → recommandation versionnée → décision d'approbateur. `REVIEW_REJECTED` est terminal et, dans la même transaction, ferme le dossier, met le batch source `RESOLVED_NO_WRITE`, écrit décision/receipt/audit/outbox; aucune présence n'est modifiée. `REVIEW_APPROVED` n'est pas terminal et n'écrit rien. Motif `NO_CORRECTION_REQUIRED` ou preuve `ALREADY_RECORDED_BY_OTHER` → `CLOSED_NO_CHANGE` + batch `RESOLVED_NO_WRITE`, pas d'ACK. Motif `CORRECTION_REQUIRED` → attente d'une commande correction idempotente; après commit correctif, `CLOSED_WITH_CORRECTION`.

## Correction et ordre transactionnel

Commande immuable avec correctionId/hash, batch/review source, cible, expectedVersion, before/after, effectiveAt, motif et preuve. Prévalidation et approbation ne mutent pas la présence. Transaction `T-COR` sérialise/revalide permission, tenant, revue approuvée, version et affectation, puis écrit ensemble présence, historique, receipt idempotent, audit, clôture revue, batch source `SUPERSEDED_BY_CORRECTION` et outbox. Échec à n'importe quelle étape = rollback intégral. Résultat inconnu = reconcile correctionId; même commande seulement. Atomicité reste à prouver sur SQLite et PostgreSQL.

## Invariants communs

1. Collision d'idempotence : aucune mutation de la ligne/batch original.
2. No-op/rejet : jamais receipt de commit de présence ni état `ACKNOWLEDGED`.
3. `originalActorId` immuable; submitter, reviewer, approver et correctionActor distincts.
4. Correction ne réutilise jamais batchId; événements antérieurs restent auditables.
5. Revue terminale et batch source sont mis à jour dans une même unité atomique observable.
6. Tentative et résultat métier restent indépendants; erreur de transport ne prouve pas l'échec métier.
