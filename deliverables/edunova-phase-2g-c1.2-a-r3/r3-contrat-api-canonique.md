# C1.2-A-R3 — Contrat API canonique proposé

**Nature : cible documentaire, non implémentée.** Les chemins ci-dessous sont contractuels proposés et ne décrivent pas les endpoints existants.

## Identité et soumission

`POST /api/v1/attendance/batches` porte `Idempotency-Key=batchId`, un `X-Request-Attempt-Id` neuf par dispatch et un hash canonique recalculé côté serveur. `tenantId` et acteur viennent de la session/membership; le corps n'est jamais autorité. Le lot est immuable après enqueue. Payload/schema/hash incompatibles avant réservation sont refusés sans réécrire une commande existante. Pour `sourceMode=OFFLINE`, joindre un permis opaque signé; ne jamais le journaliser.

Canonicalisation v1 : validation du schéma, UUID/date canonisés, doublons d'élèves refusés, entrées triées par `studentId`, ordre de champs défini, hash SHA-256 incluant le contenu scolaire et excluant les secrets/transport. Vecteurs communs TS/Python requis avant implémentation.

## Décision d'idempotence

Clé logique unique tenant + type + HMAC/version de clé(batchId). Même acteur/hash : lire le résultat existant sans mutation; `IN_PROGRESS` → 202; commit → reçu original; terminal sans écriture → reçu de décision; compacté → reçu minimal. Hash ou acteur divergent → `409 IDEMPOTENCY_KEY_COLLISION`, receipt sans données du batch, événement d'incident séparé. **La collision ne modifie aucun champ, état, receipt, compteur ou date de compaction du batch original.**

## Réconciliation

`POST /api/v1/attendance/batches/{batchId}/reconcile` est une lecture sur source primaire et vérifie tenant+owner. Réponses : `COMMITTED`, `IN_PROGRESS`, `NOT_FOUND`, `TERMINAL_NO_WRITE`, `COLLISION`. Après perte de réponse, le client conserve batchId/hash, réconcilie; `NOT_FOUND` autorise seulement le POST exact avec la même clé/hash. Deux appels concurrents sont arbitrés par contrainte unique et transaction sérialisable/équivalente. Après révocation/expiration, aucune nouvelle mutation n'est autorisée; l'accès à un reçu exact est une lecture minimale authentifiée, sous politique à valider.

## Table HTTP canonique

| HTTP | Codes métier représentatifs | Batch / revue | Receipt | Budget | Action / réconciliation |
|---:|---|---|---|---|---|
| 401 | `AUTH_REQUIRED` | Batch `AUTH_REQUIRED` | Aucun nouveau receipt | Dispatch compte si réellement envoyé | Même owner/tenant se réauthentifie; puis reconcile si issue inconnue. |
| 403 | `SCOPE_FORBIDDEN`, `AUTHORITY_REVOKED` | No-write; `NEEDS_REVIEW` selon cause | Receipt terminal seulement si décision persistée | Dispatch compte | Pas de retry automatique; voie de revue. |
| 408 | `REQUEST_TIMEOUT` | `OUTCOME_UNKNOWN` si dispatch | Receipt inconnu | Compte | Reconcile avant replay exact. |
| 409 | `ATTENDANCE_EXISTS`/`BUSINESS_CONFLICT` | `NEEDS_REVIEW`; revue distincte | Aucun reçu commit | Compte | Pas de retry générique; ouverture/consultation revue. Collision idempotence a code séparé et ne change pas l'original. |
| 410 | `PERMIT_EXPIRED`/`PERMIT_REVOKED` | terminal no-write/revue | Receipt de décision si durable | Compte | Aucun nouveau dispatch; revue et nouvelle commande uniquement par décision explicite. |
| 422 | `HISTORICAL_ASSIGNMENT_AMBIGUOUS` | `NEEDS_REVIEW` | Receipt de décision si persisté | Compte | Pas de retry; résolution métier. |
| 202 | `IDEMPOTENCY_IN_PROGRESS` | `IN_PROGRESS` | Pas de receipt final | Dispatch compte | Respecter Retry-After et réconcilier. |
| 425 | `IDEMPOTENCY_IN_PROGRESS` | `IN_PROGRESS` | Aucun receipt final | Le dispatch a compté | Attendre Retry-After, reconcile. |
| 429 | `RATE_LIMITED` | `RETRYABLE`/pause | Aucun receipt métier | Dispatch compte | Respecter le plus tardif de Retry-After/backoff; reconcile si résultat ambigu. |
| 5xx | `TRANSIENT_SERVER_ERROR` | `OUTCOME_UNKNOWN` jusqu'à réconciliation | Éventuellement commit existant | Dispatch compte | Reconcile puis replay exact si `NOT_FOUND`. |

Un receipt de batch, receipt de décision sans écriture et receipt de correction sont des types distincts. Receipt `COMMITTED` uniquement après transaction durable; refus/no-op ne signifie jamais ACK du batch.

## Événements de notification

L'outbox et le fournisseur ont des états distincts : `ENQUEUED` (transaction locale durable), `SENT` (requête fournisseur partie), `PROVIDER_ACCEPTED` (accusé fournisseur), `DELIVERED` (preuve de livraison définie par le contrat fournisseur), `FAILED` et `UNKNOWN`. Un état ne doit jamais être déduit du précédent sans reçu. La sémantique de « delivered », les tentatives, délais et rétention attendent validation métier/juridique/ops B-16; notification n'est pas dans la transaction réseau de l'utilisateur.

## Permit

`POST /api/v1/attendance/offline-permits` dérive owner/tenant de la session et retourne scope/quota exacts signés. Claims : version, `kid`, issuer/audience, permitId, tenant, owner, partition, action, périodes/classes/dates, quotas, issued/notBefore/expiry, nonce et authorizationVersion. Algorithme allowlisté, signature vérifiée côté serveur; pas de secret de signature client. Quota/révocation réévalués au commit. Détails dans `r3-securite-cles-hmac-permis.md`.

## Limite démontrée

Le code observé expose aujourd'hui `POST /attendance/bulk`, sans clé idempotente, reçu ni endpoint reconcile (source `src/presentation/api/routes/attendance.py`). Ce contrat n'est donc pas une description de production.
