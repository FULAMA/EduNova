# EduNova — Audit RBAC et isolation multi-tenant (état au 16 décembre 2026)

> **Statut : audit en cours.** Ce document consigne les contrôles exécutés et les preuves disponibles. Il ne constitue pas une certification de sécurité ni une autorisation de mise en production.

## 1. Périmètre observé

Inventaire statique des routes dans `src/presentation/api/routes` : **37 fichiers, 221 opérations HTTP**.

- **211 opérations** exposent une dépendance de sécurité explicite dans leur route ou leurs paramètres : authentification, contexte tenant, rôle, permission ou rôle actif.
- **10 opérations** n'exposent pas de dépendance de sécurité directe : neuf flux d'authentification/bootstrap (`register-establishment`, `register`, `login`, `select-tenant`, `google/nonce`, `google`, `refresh`, `logout`, `2fa/login`) et `GET /permissions/catalog`.
- Les flux d'authentification sont volontairement accessibles sans session classique, mais doivent valider leurs jetons, secrets, limites de débit, révocations et appartenances selon leur contrat propre.
- `GET /permissions/catalog` ne retourne que des clés de permissions statiques. Aucune donnée de tenant ou donnée personnelle n'est exposée.
- `GET /announcements/published` utilise le rôle d'appartenance actif comme dépendance ; il ne s'agit pas d'une route anonyme.

L'inventaire AST est un contrôle de surface, pas une preuve d'autorisation. Les contrôles métier et l'accès aux objets doivent également être vérifiés dans les use cases et repositories.

## 2. Contrôles confirmés dans le code et les tests

- Le contexte tenant est déterminé par l'appartenance active ; un claim tenant du JWT ne remplace pas le contexte d'appartenance validé.
- Les rôles du JWT ne sont jamais la source d'autorité : deux tests de régression confirment qu'un token portant `ADMIN` ne donne pas les droits à un membre `STUDENT`, et qu'un token ancien `STUDENT` ne retire pas les droits d'un membre dont le rôle actif en base est `ADMIN`.
- Les endpoints publics d'inscription et de connexion sont limités par IP ; le login Google dispose désormais aussi d'une limite de 15 tentatives/minute, en complément du nonce à usage unique et du contrôle d'identité Google. Un test HTTP vérifie le refus 429 au-delà du seuil.
- Les accès aux portails parent et élève vérifient le rattachement au dossier demandé avant de retourner les données.
- Les accès aux documents étudiants et aux documents officiels sont filtrés par tenant, étudiant et identifiant de document ; les fichiers chiffrés échouent de manière fermée si la clé documentaire n'est pas configurée.
- Les enseignants sont limités aux classes/affectations qui leur sont attribuées dans les workflows de présence et de résultats.
- Les rôles financiers non autorisés ne peuvent pas modifier les profils étudiants, les habilitations ou les décisions administratives réservées.
- L'affectation des rôles financiers rejette les auto-affectations, les rôles privilégiés et les modifications inter-tenant.
- Les délégations sont bornées à 30 jours, non transitives, non auto-attribuables, et deviennent inopérantes si le délégant n'est plus membre actif.
- Durcissement complémentaire : le repository de permissions exige désormais simultanément `memberships.active = 1` et `lifecycle_status = 'ACTIVE'`. Une incohérence entre le booléen historique et le cycle de vie ne permet donc pas à un membre suspendu de conserver des permissions ou de déléguer.
- Le même contrôle de cycle de vie est désormais appliqué aux affectations du Secrétariat et des plans de suivi pédagogique : un membre suspendu avec `active = 1` ne peut plus recevoir de dossier ni de plan de suivi. Les notifications de nouvelles demandes documentaires et les métriques du copilote excluent également les adhésions dont `lifecycle_status` n’est pas `ACTIVE`.
- Isolation supplémentaire : `SQLiteLifecycleAuditRepository.list_for_aggregate` exige désormais un `tenant_id` explicite et filtre systématiquement par tenant. Le paramètre auparavant facultatif permettait à un appelant interne d’omettre le filtre et de lire les événements d’un même agrégat provenant d’autres établissements. Test de non-régression multi-tenant ajouté.
- `permissions.manage` et `permissions.delegate` ne peuvent pas être accordées par override ni déléguées.
- Les overrides DENY expirés ne bloquent plus les permissions/délégations : le test de régression `test_expired_deny_override_does_not_block_grantors_delegation` passe.
- L'analyse statique des dépendances de routes ne relève aucune permission appelée mais absente du catalogue (`12` clés utilisées, `0` manquante). Les rôles explicites des routes correspondent aux rôles canoniques ; `TEACHER` est normalisé vers `PROF`. `ACCOUNTANT` et `CASHIER` passent par les gardes financières dédiées et les contrôles de permission.
- La matrice financière est cohérente : ADMIN/DIRECTION/ACCOUNTANT/CASHIER peuvent accéder aux fonctions financières de lecture/paiement autorisées ; seules ADMIN/DIRECTION/ACCOUNTANT peuvent créer/corriger les écritures ; seules ADMIN/DIRECTION peuvent administrer les types de frais et les opérations de gestion réservées.

## 3. Exécutions de tests ciblées

Les groupes ci-dessous ont tous terminé avec un code de sortie 0. Ils se chevauchent partiellement ; leurs totaux ne doivent donc pas être additionnés comme un nombre unique de tests. Après le durcissement de la validation du cycle de vie des membres, un nouveau groupe de 58 tests (permissions, rôles de membres, portails, documents officiels et RBAC financier) a également réussi.

| Groupe | Résultat |
|---|---:|
| RBAC, isolation, portails, documents, RH, permissions, Secrétariat, finance ciblée | 112 passed |
| Authentification, inscription, sélection tenant, sessions, 2FA, identité Google | 72 passed |
| Membres, étudiants, import CSV, années scolaires, affectations enseignants | 89 passed |
| Présences, litiges de notes, bulletins, communications, horaires | 40 passed |
| Configuration académique, politiques, structures, délibérations et concurrence | 79 passed |
| IA pédagogique, copilote, décisions métier et repositories académiques | 51 passed |
| Facturation, arriérés, affectations de frais, paiements et rapprochement | 59 passed |
| Noyau d'interopérabilité transactionnelle et flux intermodules ciblés | 71 passed |
| Autorisation, rôles JWT et limitation du login Google après durcissement | 21 passed |
| Secrétariat, plans de suivi, copilote et régressions d’adhésions suspendues | 15 passed |
| Portails parent/élève, documents officiels, demandes et inscriptions | 37 passed |
| Permissions, autorisations HTTP, finance, audit lifecycle et catalogue académique | 46 passed |
| Présences, facturation, RBAC financier, intelligence financière et RH | 57 passed |

Deux avertissements de dépendances apparaissent dans les groupes HTTP : dépréciation OpenTelemetry et dépréciation de l'intégration `httpx`/Starlette. Aucun de ces avertissements n'a fait échouer les tests.

## 4. Noyau d'interopérabilité — état distinct

Le noyau durable `outbox/inbox` est ajouté via la migration 070. Deux événements sont actuellement définis :

- `academic.subject_result_added@1`, persisté avec l'enregistrement académique dans la même transaction ;
- `documents.school_request_resolved@1`, persisté avec le rejet ou l'émission d'un document officiel, puis consommé par `secretariat.auto-completion`.

Les effets du consommateur et son marqueur inbox sont atomiques. Les échecs sont rejouables avec backoff exponentiel et passent en `DEAD` après le nombre maximal de tentatives. Le worker supervisé est disponible via `python -m src.infrastructure.events.worker`, mais n'a pas été lancé sur la base persistante. Les événements sans consommateur restent en attente, sans perte silencieuse.

Les tests ciblés couvrent la livraison idempotente, le rollback des effets partiels, le dead-letter, l'immutabilité des payloads, la migration et la clôture automatique des dossiers du Secrétariat.

## 5. Limites et travaux restant à faire

1. Finir les contrôles endpoint par endpoint des droits sur les objets, en particulier les mutations administratives, RH, financières et les actions de secrétariat ; les tests existants ne remplacent pas une revue complète de chaque chemin de code. Le balayage des requêtes SQL d’adhésion a identifié et corrigé les usages de `active = 1` sans contrôle de `lifecycle_status` dans les repositories du Secrétariat, du suivi pédagogique, des notifications documentaires et du copilote.
2. Compléter les scénarios d'escalade de privilèges avec combinaisons de rôles, overrides, délégations, membres suspendus/révoqués et contextes tenant multiples.
3. Vérifier les dépendances indirectes, middleware, tâches planifiées et accès repository qui ne sont pas visibles dans les décorateurs HTTP.
4. Le rate limiter actuel est en mémoire et local au processus. Avant un déploiement multi-worker ou multi-instance, le remplacer par un backend partagé (Redis ou équivalent) et configurer explicitement les reverse proxies de confiance pour éviter qu'un proxy commun ne fasse partager le quota IP à tous les utilisateurs.
5. Ajouter la supervision opérationnelle de l'outbox : métriques, alertes, inspection/rejeu autorisé des événements `DEAD`, rétention et audit.
6. Étendre l'interopérabilité à l'inscription/transfert, RH, bulletins et Migration Bridge après validation de leurs contrats.
7. Les exécutions longues via le pont de commande ont été interrompues à environ 120 secondes (une fois à 45 % sur toute la suite d'intégration, puis à 96 % sur un groupe de 161 tests), sans traceback. Le groupe de 161 tests passe par sous-groupes : 72 tests d'authentification et 89 tests membres/étudiants/affectations réussissent séparément. L'arrêt observé correspond à la limite d'exécution du canal de commande, pas à un échec pytest identifié. Les suites longues doivent être réparties en lots plus petits pour obtenir un code de sortie fiable.

## 6. Hygiène du dépôt

- Branche : `dev/edunova-completion-2026-12-14`
- HEAD observé : `4c95abe63f4f694c122f0b62dbbd9de0d7223b2a`
- `ruff check` sur les fichiers du noyau : succès.
- `compileall` sur les fichiers Python concernés : succès.
- `git diff --check` : succès ; seuls des avertissements Git de conversion LF/CRLF sont apparus.
- Bases protégées `edunova.db`, `.local-data/edunova_dev.sqlite3` et `.local-data/runtime-validation.sqlite3` : aucune modification signalée par Git.
- Aucun commit, push ou déploiement effectué.


## 2026-12-16 — Mutations RH, affectations et frontière UID/tenant

### Correctifs appliqués
- Le dépôt d'inscriptions exige désormais `tenant_id` pour `find_by_id`. La clause SQL est systématiquement `WHERE id = ? AND tenant_id = ?`; le mode de lecture non-scopé a été supprimé.
- Les cas d'usage de transfert, retrait et diplomation transmettent le tenant actif au dépôt avant toute mutation. Un identifiant d'inscription deviné depuis une autre école devient introuvable dans le contexte courant.
- La création d'un dossier RH exige une membership avec `active = 1` ET `lifecycle_status = 'ACTIVE'`.
- Les affectations RH de type `CLASS` et `SUBJECT` exigent un `target_id` et vérifient que la cible appartient au même `tenant_id`. Les affectations vers une classe ou matière d'une autre école sont refusées.

### Tests de régression
- Ajout de tests RH pour le flag `active` inactif, l'absence de cible et une classe cible appartenant à un autre tenant.
- Suite ciblée RH + affectations enseignants + dépôt d'inscriptions : **26 tests passés**.
- Tests HTTP cross-tenant ajoutés pour le profil RH, les contrats, les affectations de classe, le retrait/transfert d'une inscription et le changement frauduleux d'UID tenant dans le JWT : **3 tests passés**.
- Ruff, `compileall` et `git diff --check` passés. Les avertissements de normalisation CRLF de Git sont préexistants et ne constituent pas des erreurs.

### Contrat UID établissement
- L'identifiant d'autorité d'un établissement reste le UUID `tenant_id` chargé depuis le JWT puis validé contre le tenant actif et la membership côté serveur.
- Les opérations métier ne doivent pas accepter un `tenant_id` fourni par le corps HTTP comme source d'autorité. Les identifiants d'objets (élève, inscription, classe, matière, personnel) doivent être résolus dans le tenant extrait du contexte authentifié.
- Les nouveaux contrats d'interopérabilité devront transporter explicitement `tenant_id` comme partition de données, mais le consommateur devra toujours vérifier l'autorisation et l'appartenance de l'objet à ce tenant.

### Points encore à auditer
- Vérifier l'ensemble des mutations RH et l'acceptation/révocation des invitations par tests HTTP cross-tenant, pas seulement au niveau repository.
- Étendre les scénarios adversariaux à l'inscription et aux transferts HTTP (UID A avec IDs d'objets B), puis aux événements outbox/inbox et au Migration Bridge.

## Complément d'audit — mutations RH et tenant UID (16/12/2026)

- Ajout d'un scénario HTTP inter-tenant couvrant la décision d'une demande de congé et la révocation d'une invitation appartenant à un autre établissement. Les deux opérations renvoient 404 et l'état des ressources étrangères reste `PENDING`.
- Les tests couvrent désormais les mutations RH de profil, contrat, affectation, congé et invitation, en plus des mutations d'inscription/retrait/transfert et du contrôle de contexte JWT/tenant.
- Vérification du modèle d'identité : `TenantContext.tenant_id` est l'UUID canonique du tenant. Il est dérivé du contexte authentifié, puis validé par l'existence du tenant et la membership correspondante. Les routes ne prennent pas un tenant UID arbitraire dans le payload pour déterminer leur périmètre.
- Vérification de l'affectation enseignante : le cas d'usage résout membership, classe, matière et année scolaire dans le tenant demandé; les lectures et révocations du dépôt incluent `tenant_id` dans leurs prédicats.
- Groupe de validation relancé : 30 tests réussis (`test_hr_enrollment_tenant_isolation_http`, `test_teacher_assignment_http`, `test_staff_hr_repository`, `test_sqlite_enrollment_repository`). Ruff, compileall et `git diff --check` réussis. Les avertissements Git de normalisation LF/CRLF concernent le worktree existant.
- Aucun commit, push, déploiement ou accès aux bases persistantes.

### Limites restantes avant Migration Bridge

- Compléter les tests de course/concurrence sur acceptation d'invitation et décisions de congé.
- Étendre les tests inter-tenant aux mutations académiques liées aux notes et aux transferts avec plusieurs établissements actifs pour un même utilisateur.
- Vérifier la propagation de l'UUID tenant dans chaque enveloppe d'événement outbox/inbox et dans les clés d'idempotence avant d'élargir les flux inter-modules.

## Contrôle du noyau d'interopérabilité — tenant UID (16/12/2026)

- Vérification du codec d'événements : le `tenant_id` présent dans le payload est comparé au `tenant_id` de l'enveloppe outbox avant décodage métier.
- Vérification du schéma : `integration_outbox.tenant_id` et `integration_inbox.tenant_id` sont obligatoires et référencent `tenants(id)`; la clé d'idempotence inbox est composée de `(tenant_id, consumer_name, event_id)`.
- Vérification transactionnelle : le dispatcher effectue le traitement du consommateur, l'écriture inbox et le passage outbox à `DELIVERED` dans la même transaction SQLite. Une erreur provoque le rollback des effets et l'enregistrement d'une tentative.
- Nouveau test de régression : une enveloppe portant le tenant A avec un payload portant le tenant B est rejetée; aucun effet métier ni marqueur inbox n'est écrit.
- Tests du noyau événementiel et de sa migration : 15 tests réussis avant ajout du scénario; le fichier du dispatcher passe désormais à 5 tests réussis.
- Le noyau est actuellement fiable pour les deux types d'événements déjà supportés. Il ne faut pas encore le considérer comme une interopérabilité générale : l'ajout des flux RH, transfert, finance et bulletins exigera des contrats versionnés, des règles de minimisation des données et des tests E2E tenant-scoped.
