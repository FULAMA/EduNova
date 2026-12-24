# C1.2-A-R3 — Audit final de cohérence R1/R2

**Statut : consolidation documentaire proposée. Aucune proposition n'est ratifiée par ce document.**

## Périmètre et preuve

Sources examinées : dix fichiers R1, dix fichiers R2, sept livrables R4, cinq livrables C1.1-R3.1, six livrables C1.2-A, les sept documents C1.1/C1 de `docs/audits/implementation/`, ainsi que les sources attendance citées dans le registre de preuves R3. HEAD observé `a9100ba71f3c68c7a91284416ff4b8091becf0ff`, branche attendue. Aucune base, commande de test ou service n'a été utilisé.

## Contradictions résolues au niveau de la proposition

| Sujet | Canon proposé | Limite de décision |
|---|---|---|
| Permis actifs (A1) | Un permis ordinaire actif par tenant/owner. Un deuxième permis ne serait possible qu'avec politique explicite, partition distincte et événement d'exception. | Les quotas et l'exception restent à approuver par CTO et établissement (B-01). |
| Retry manuel (A2) | Plafonds cumulatifs : min(3 par heure et owner+batch, 10 par heure et partition). Comptage serveur atomique à `DISPATCHED`, déduplication par attemptId; compteur tenant supplémentaire à définir par mesure. | 10/partition est candidat R2, pas un seuil ratifié. |
| Retry auto (A3) | Huit dispatchs sur fenêtre glissante de 24 h, première incluse. Timeout post-dispatch compte; échec local prouvé avant dispatch ne compte pas. Respecter le plus tardif de Retry-After et backoff; si hors fenêtre, pause sans raccourcir. | Les paramètres restent CTO_APPROVAL_REQUIRED. |
| Revue et correction | Rejet/no-op ferme la revue et le batch source `RESOLVED_NO_WRITE` atomiquement. Approbation n'écrit rien. Correction approuvée écrit présence, historique, receipt, audit, clôture de revue et batch source dans une transaction logique unique. | Atomicité réelle non démontrée (B-14). |
| Affectations | Intervalle métier `[effectiveFrom,effectiveTo)`, dates civiles dans le fuseau IANA du tenant; timestamps d'audit UTC. | Transfert intrajournalier reste en revue, sans règle inventée (B-06). |
| Rétention | Séparer payload, receipt, tombstone, revue, correction, audit et outbox. | Toute durée et purge restent bloquées par validation juridique (B-05/B-16). |

## Contradictions restantes / blocages

Les règles d'établissement sur rôle d'opérateur, no-op, transfert et exception mono-personne n'ont pas de signatures. Aucun avis juridique RDC avec texte/article/source n'est présent. Il n'existe pas de preuve exécutée R3 pour endpoint idempotent/permis, atomicité batch-review-correction, parité SQLite/PostgreSQL, rotation HMAC, notifications ou navigateur/authenticator. Les dossiers restent proposés, pas ratifiés.

## Conclusion

La proposition ci-dessus donne un vocabulaire partagé aux 14 artefacts R3. Elle ne libère pas l'implémentation. Les statuts et conditions détaillés se trouvent dans `r3-matrice-decisions-b01-b16.md` et `r3-decision-cto-finale.md`.
