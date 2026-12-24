# C1.2-A-R3 — Retry et réconciliation proposés

## Budgets

Plafond candidat uniforme : huit dispatchs automatiques dans une fenêtre glissante de 24 h, dispatch initial inclus. Trois dispatchs manuels/heure par couple owner+batch et dix/heure par partition sont deux plafonds cumulés : appliquer le minimum restant. L'agrégation partition/tenant évite qu'un nouveau batch contourne le plafond; un budget tenant de charge doit être calibré. Les compteurs sont autoritatifs côté serveur, atomiques, indexés par tenant/owner/partition/batch/période et `attemptId` unique. Les replays exacts ne consomment pas de slot de mutation; un dispatch HTTP réel est compté même si timeout. Valeurs non ratifiées (B-01/B-10).

## Attempt

`RESERVED` ne consomme rien. `DISPATCHED` durable juste avant invocation réseau consomme une unité. Échec prouvé avant fetch → `CANCELLED_PRE_DISPATCH`, zéro. Après dispatch sans réponse → `OUTCOME_UNKNOWN`, budget consommé, reconciliation obligatoire. Crash entre persist DISPATCHED et fetch peut conservativement consommer un slot; l'idempotence empêche d'en déduire un commit.

## Backoff / Retry-After

Backoff full jitter, caps candidats 2/4/8/16/32/64/128 s après l'envoi initial. Attendre `max(Retry-After, backoff)`. Parser secondes ou date HTTP; date interprétée avec `Date` serveur quand fourni. En-tête malformé : backoff, journaliser classe sans secret/PII. Délai au-delà de la fenêtre : `RETRYABLE_PAUSED`; ne jamais raccourcir. 401 suspend en attendant même owner; erreurs métier 403/409/410/422 ne sont pas relancées automatiquement.

## Réconciliation

Sur issue inconnue, appel de lecture strongly consistent sur primary avec tenant+owner+batchId+hash. Résultats :

| Résultat | Action |
|---|---|
| `COMMITTED` | Vérifier receipt tenant/owner/batch/hash/version, persister et marquer ACK. |
| `IN_PROGRESS` | Attendre Retry-After et relire. |
| `NOT_FOUND` | Reposter exact même batchId/hash; contrainte unique arbitre toute course. |
| `TERMINAL_NO_WRITE` | Appliquer code et receipt de décision, jamais ACK; ouvrir/mettre à jour la revue prévue. |
| `COLLISION` | Tentative séparée; ne pas modifier l'original ni réessayer avec cette clé. |

La lecture après révocation est limitée à une session authentifiée du owner du tenant originel et au receipt minimal exact; pas de réactivation du permis ni de mutation. L'expiration de permis interdit toute nouvelle écriture. Une ancienne opération committée reste réconciliable comme lecture si la politique d'accès le permet. Collision ne révèle ni hash ni payload original.

## Codes et reprise

408/425/429/5xx : budget de dispatch compté si la requête est partie; reconcile si incertain. 403, 409 métier, 410, 422 : no retry. 409 collision est un code métier distinct. Retry manuel requiert identité/tenant d'origine, partition déverrouillée, payload hash inchangé, scope encore autorisé et compteurs disponibles. Règles à confirmer CTO et à prouver par ATT-T01..T08, API-T08..T12 et tests concurrency, non exécutés.
