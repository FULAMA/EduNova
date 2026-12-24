# C1.2-A-R3 — Sécurité HMAC, clés et permis

## HMAC et compaction

Proposition : chaque empreinte stocke `keyVersion`/`kid` et un label de format. Domain separation obligatoire avec encodage canonique non ambigu : tenant, type d'opération et champ (`batch-id`, `actor`, `payload-hash`) séparés par contexte distinct. Pas de réutilisation d'un digest d'un contexte à l'autre. Secrets et tokens ne vont ni dans les logs, ni dans l'URL, ni dans telemetry.

Après compaction, conserver seulement HMAC tenant-scoped de batchId, acteur, hash, issue, timestamps, receipt opaque et version de clé si autorisé par rétention. Une clé ancienne reste vérificatrice tant qu'une ligne/alias en dépend. Une HMAC n'est pas dérivable de la nouvelle clé si l'identifiant source n'existe plus. Avant rotation destructive, migration transactionnelle d'alias vers nouvelle version, preuve d'absence de collision, double lecture contrôlée puis retrait. Tombstone ne peut être écrasé sur collision.

Compromission suspectée : fail closed pour émission/acceptation sous clé compromise, préserver journaux minimaux et ouvrir incident; déterminer fenêtre et tenants exposés; révoquer le `kid`; ne pas re-hasher silencieusement; rotation d'alias avec autorisation et audit. Conservation des anciennes clés n'est pas illimitée par défaut : dépendance, date de retrait et preuve de migration doivent être documentées. Aucun KMS/HSM n'est établi par les pièces examinées; custody et sauvegarde restent à prouver.

## Permis offline

Capability signée, limitée à action `attendance.bulk.write`, tenant, owner, partition logique, année/périodes/classes/dates, quotas, issued/notBefore/expiry, nonce, issuer/audience, authorizationVersion, tokenVersion et `kid`. Serveur garde registre de statut/quota et vérifie signature allowlist, scope, membership/permission et révocation au point d'écriture. `partitionId` n'est pas preuve de matériel. Un permis ne confère ni approbation ni droit après révocation, et ne permet aucun transfert d'utilisateur/tenant.

La session authentifiée doit correspondre à tenant+owner. Permis expiré/révoqué interdit nouvelle mutation, mène à décision no-write/revue selon cause; réconciliation d'un résultat déjà inconnu reste une lecture autorisée contrôlée. Le token client n'est jamais clé HMAC serveur.

## Rotation, alias et replay

1. Publier nouvelle clé avec `kid` et versions de format; l'ancienne reste verify-only.
2. Écrire nouveaux enregistrements avec clé active.
3. Construire/valider alias tenant-scoped dans une transaction, sans effacer source tant que chaque ligne n'est pas migrée.
4. Vérifier replays exacts avant/après compaction, collision sans mutation de tombstone et concurrence multi-worker.
5. Retirer ancienne clé seulement après inventaire complet, tests et approbation sécurité.

Pas de rejeu après compaction basé sur clair PII : l'empreinte et version permettent recherche/issue minimale. Si preuve cryptographique de rapprochement manque, rester en revue/blocked plutôt qu'accepter un identifiant potentiellement réutilisé.

## Limites et preuves

Il n'existe dans les sources observées aucune preuve que le permis signé, un KMS/HSM ou le schéma HMAC cible est implémenté. Exiger inventaire des dépendances cryptographiques existantes, threat model, vectors tamper/unknown-kid/rotation, incident drill et tests replay/compaction; B-03/B-04 restent `TECHNICAL_EVIDENCE_REQUIRED`.
