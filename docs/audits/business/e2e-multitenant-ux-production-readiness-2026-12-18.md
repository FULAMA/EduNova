# EduNova — Audit E2E multi-tenant, UX et préparation production
Date : 18 décembre 2026
Branche : état de travail local (aucun commit, push, merge ou déploiement)
Environnement de qualification : base jetable `.local-data/e2e-multitenant-20261218.sqlite3`

## 1. Verdict exécutif

**Statut : NON PRÊT POUR UNE MISE EN PRODUCTION PUBLIQUE.**

Les parcours d'authentification, les tests front et plusieurs suites HTTP métier passent. L'isolation des opérations protégées a été sondée à partir du contrat OpenAPI. Cependant, la campagne complète backend est encore en cours au moment de cette version du rapport et affiche déjà des échecs. La preuve de charge ne porte que sur l'endpoint de santé et ne représente pas la charge des opérations scolaires. La persistance principale repose sur SQLite en mode journal DELETE, avec un verrou d'écriture unique : cela ne constitue pas une base cible satisfaisante pour un SaaS multi-établissements à grande échelle.

Ce rapport distingue les preuves obtenues, les tests non exécutés et les risques encore ouverts. Aucun statut PASS n'est attribué à une fonctionnalité sans preuve.

## 2. Environnements et protection des données

- API de qualification : `127.0.0.1:8041`.
- Frontend de qualification : `127.0.0.1:5180`.
- Base jetable dédiée : `.local-data/e2e-multitenant-20261218.sqlite3`.
- Les tests de création d'établissement et de connexion ont été activés uniquement contre cette base isolée.
- Les bases protégées `edunova.db`, `edunova_dev.db`, `.local-data/runtime-validation.sqlite3` et `.local-data/uat-final-20261216.sqlite3` n'ont pas été utilisées ni modifiées.
- Les serveurs temporaires de qualification 8041/5180 ont été arrêtés après les tests ; les services préexistants 8031/5178 répondent toujours HTTP 200.
- Aucun déploiement, commit, push ou merge.

## 3. Résultats des tests

| Campagne | Résultat | Interprétation |
|---|---:|---|
| Tests frontend Vitest | 294/294 PASS, 64 fichiers | Régression frontend automatisée |
| Suites backend ciblées multi-tenant/métier | 90 PASS | 10 suites ciblées |
| Tests ciblés inscription/authentification/délibération | 47 PASS | 3 suites supplémentaires |
| Suites des 5 échecs initiaux après correction | 23/23 PASS | Délibération, documents élèves, affectations et promotion |
| Campagne backend complète initiale | 1 915 PASS / 5 FAIL | Les 5 causes ont été diagnostiquées et corrigées dans les tests |
| Campagne backend complète après correction | EN COURS, 45 % au dernier relevé | Nouvelle exécution intégrale lancée après correction des cinq fixtures ; résultat final en attente |
| E2E navigateur complet Playwright | 11/11 PASS | Authentification, inscription, connexion, erreurs, CORS, UX |
| E2E UX Playwright | 3/3 PASS | 360, 390, 768, 1366 px ; visibilité mot de passe ; validation |
| E2E inscription + connexion ciblé | 2/2 PASS | Création réelle d'établissement puis connexion, base jetable |
| E2E authentification initiale | 5 PASS, 3 SKIP | Les mutations étaient désactivées lors de ce premier passage |
| Routes sécurisées sans authentification | 259/259 refusées en 401 | Aucun 2xx sur ce sondage HTTP |
| Charge endpoint `/health` | 500/500, 0 échec | 338,17 req/s ; p50 53,14 ms ; p95 164,56 ms ; p99 248,01 ms |
| Build frontend | PASS | Vite + TypeScript |
| Oxlint frontend | 0 erreur, 1 warning | Warning préexistant dans PlatformControlPage.tsx:44 |
| Ruff sur `src` et `tests` | PASS après correction | F841 corrigé dans le test guardian partagé |
| Bandit sur `src` | 0 High ; 5 Medium ; 1 Low | Six alertes restantes, revue manuelle nécessaire |
| Intégrité base E2E | PASS | `PRAGMA integrity_check = ok` |
| Sauvegarde/restauration SQLite | PASS | Snapshot API SQLite ; intégrité et nombres de tenants/utilisateurs identiques |
| Vérification des clés étrangères E2E | PASS | 0 violation ; 14 tenants et 14 utilisateurs de test |
| Cohérence dépendances Python | PASS | `pip check` : aucune dépendance cassée |

### 3.1 Suites backend ciblées exécutées

90 tests ont réussi dans les suites suivantes :
- isolation HTTP entre deux tenants : profils RH, contrats, affectations de classe, congés, invitations, retrait, diplomation, transfert et jeton tenant sans adhésion ;
- isolation HTTP RH / inscriptions ;
- gestion des élèves ;
- portail parent ;
- portail élève ;
- affectations et rôles des membres ;
- authentification Google ;
- dépôt des permissions ;
- affectations enseignants ;
- bulletins ;
- intelligence financière.

Deux avertissements de dépendances ont été observés : dépréciation OpenTelemetry et dépréciation de l'intégration Starlette TestClient avec httpx. Ils ne font pas échouer les tests, mais doivent être traités avant la prochaine montée de version des dépendances.

### 3.1.1 Diagnostic des cinq échecs initiaux
Les cinq tests en échec ne révélaient pas cinq régressions applicatives : ils exposaient des scénarios de test obsolètes ou incomplets.
- Délibération : le test envoyait GET alors que la préparation est une commande POST ; la lecture GET ne fait que consulter une délibération déjà préparée.
- Portail élève : le test liait un compte à un élève sans inscription active ; le contrôle d'accès refusait correctement la demande. La fixture crée maintenant une véritable inscription active.
- Affectations : deux tests utilisaient des INSERT positionnels avec trois valeurs alors que la table comporte quatre colonnes ; ils précisent maintenant les colonnes attendues.
- Promotion : le scénario utilisait la portée PERIOD alors que la promotion annuelle exige ANNUAL.
Les cinq tests corrigés ont réussi individuellement, puis les trois fichiers métier concernés ont réussi à 23/23. Aucun contournement des règles d'accès métier n'a été introduit.

### 3.2 Parcours utilisateur navigateur

Les tests UX Playwright valident :
- rendu et absence de débordement horizontal à 360, 390, 768 et 1366 pixels ;
- zone de soumission d'au moins 44 px ;
- bascule afficher/masquer le mot de passe ;
- erreurs de validation de l'adresse email et du mot de passe ;
- création effective d'un établissement (HTTP 201) et présence de son identifiant dans le message de succès ;
- connexion avec le compte créé.

Le test d'inscription initial supposait à tort une redirection vers `/login`. L'interface conserve volontairement le formulaire et le code établissement pour permettre à l'administrateur de le copier. Le test a été corrigé pour vérifier la réponse métier HTTP 201 et le message de succès. Après correction d'un sélecteur Playwright ambigu (le bouton Google avait aussi un nom commençant par « Se connecter »), la campagne navigateur finale exécutée sans retry a terminé à 11/11 PASS. Une exécution précédente avait produit 9 PASS et 2 FAIL : les inscriptions ont reçu HTTP 429 après dépassement de la limite configurée de 5 créations par IP sur 900 secondes, puis le test de connexion dépendant a échoué en cascade. Après redémarrage du processus, la campagne complète est passée. Ce comportement confirme l'effet de la limitation de débit locale et doit être pris en compte dans les tests et dans la politique de production, notamment lorsque plusieurs établissements partagent une même IP publique.

### 3.3 Sondage des routes protégées

259 opérations déclarées protégées dans OpenAPI ont été interrogées sans jeton. Résultat : 259 réponses HTTP 401, aucune réponse 2xx. C'est une preuve positive de rejet des appels anonymes, mais pas une preuve suffisante de l'isolation entre deux tenants authentifiés.

### 3.4 Charge et résilience

500 requêtes concurrentes (concurrence plafonnée à 25) sur `/health` ont donné 500 réponses réussies. Ce test confirme uniquement que le serveur local répond sous cette charge légère. Il ne valide ni les lectures/écritures de notes, ni les paiements, ni la génération des bulletins, ni la concurrence entre caissiers.

Un snapshot de la base de qualification a été copié via l'API SQLite `backup()`. La source et la copie ont toutes deux passé `PRAGMA integrity_check`, avec les mêmes nombres de tenants et d'utilisateurs. Il s'agit d'un test de capacité de sauvegarde ponctuel, pas d'une procédure automatisée de sauvegarde ni d'un exercice complet de restauration en production.

## 4. Revue sécurité

### Points positifs prouvés
- Les routes protégées refusent les appels sans authentification.
- Les suites métier ciblées multi-tenant passent.
- Le test d'inscription crée un établissement et son compte administrateur dans la base jetable.
- La connexion avec ce compte fonctionne.
- L'intégrité SQLite et la copie de sauvegarde ont été vérifiées.

### Alertes Bandit restantes
Six alertes demeurent :
- cinq alertes B608 sur du SQL dynamique dans l'outbox, les affectations RH, la récupération des notes et la liste des événements d'intégration ;
- une alerte B105 sur l'URL fixe du point d'échange de jetons Google.

La revue manuelle des cinq B608 a identifié les sources suivantes : les clés d'événements proviennent de l'allowlist `_event_key`; la table RH provient du mapping constant CLASS/SUBJECT; les IDs d'évaluations sont relus depuis la base avant de construire le nombre de paramètres `?`; les filtres de la console plateforme sont assemblés uniquement à partir des clauses constantes `status = ?` et `tenant_id = ?`. Les valeurs restent passées séparément. Le B105 correspond à l'URL publique fixe du point d'échange OAuth Google, pas à un secret. Ces alertes sont donc des faux positifs dans les usages observés, mais elles ne doivent pas être simplement ignorées : conserver des tests négatifs d'injection et documenter ces constructions. Aucune alerte Bandit High n'a été détectée.

Deux défauts de qualité de code signalés par Bandit ont été corrigés : les échecs d'envoi de notification d'accueil et de télémétrie d'incident sont maintenant journalisés sans faire échouer l'opération principale ; un assert de chemin de reprise a été remplacé par une erreur explicite. Un test contenait aussi une variable de réponse inutilisée ; l'assertion HTTP attendue a été ajoutée.

## 5. Expérience utilisateur — appréciation

### Points validés
- L'écran de connexion reste utilisable sur mobile, tablette et desktop dans les largeurs testées.
- Les erreurs de champs sont exposées par `aria-invalid` et un texte explicite.
- Le contrôle de visibilité du mot de passe est utilisable.
- L'inscription fournit l'identifiant d'établissement et le conserve dans un message visible, choix utile pour éviter que l'administrateur perde le code nécessaire à la connexion.
- Les parcours de création d'établissement et de connexion sont désormais testés dans un vrai navigateur contre l'API.

### Parcours encore à éprouver en UAT authentifiée
- direction : création de l'année, structure, classes, inscriptions, délibération, validation et édition du bulletin ;
- secrétariat : demande, affectation, traitement, pièces jointes, clôture et historique ;
- enseignant : affectation, saisie de notes, présence et correction autorisée ;
- parent : rattachement vérifié à l'élève, consultation de résultats, absences et paiements ;
- comptable : frais, remises, échéanciers, rapprochement et états financiers ;
- caissier : encaissement, reçu, annulation contrôlée, clôture de caisse et rapprochement ;
- changement d'établissement actif et utilisateur multi-tenant ;
- réseau lent, coupure, reprise, double clic, session expirée et appareils mobiles de faible capacité.

Ces scénarios ne sont pas déclarés PASS par le simple fait que leurs API disposent de tests d'intégration.

## 6. Préparation production et échelle — risques bloquants

### P0 — Base de données de production
La base de qualification observée est en journal mode `DELETE`. SQLite reste un moteur mono-écrivain, même si les lecteurs peuvent être optimisés. Pour un ERP SaaS multi-écoles avec paiements, notes, délibérations et utilisateurs concurrents, adopter PostgreSQL avant ouverture publique. Prévoir :
- migrations testées sur PostgreSQL ;
- contraintes tenant et index composites `(tenant_uid, id)` ;
- politiques Row-Level Security comme défense en profondeur ;
- transactions et contraintes d'unicité adaptées aux opérations financières ;
- stratégie de migration SQLite vers PostgreSQL avec réconciliation et contrôle des pertes.

### P0 — Isolation tenant
Maintenir l'identité de tenant dérivée du jeton et de l'adhésion active côté serveur. Pour PostgreSQL, propager le tenant dans la transaction et appliquer RLS ; tester les accès croisés en lecture, écriture, exports, fichiers, tâches asynchrones, recherche, notifications et caches. Un simple filtre dans l'interface ne constitue jamais une frontière de sécurité.

### P0 — Limitation de débit
Le rate limiter connu est en mémoire du processus. Il ne partage pas les compteurs entre plusieurs workers ou instances. Le remplacer par un mécanisme partagé (Redis ou équivalent) avec quotas par IP, acteur, tenant et route sensible ; tester les rafales et le contournement multi-instance.

### P1 — Sauvegardes et reprise
- sauvegardes chiffrées et planifiées ;
- rétention définie et copie hors machine ;
- vérification automatique de chaque sauvegarde ;
- exercices périodiques de restauration complète ;
- objectifs RPO/RTO contractuels ;
- restauration d'un seul tenant si l'architecture le permet, sans exposer les autres.

### P1 — Observabilité et exploitation
- journaux structurés avec correlation_id, tenant_uid non sensible, acteur et route ;
- métriques RED (requêtes, erreurs, durée), saturation DB, files d'attente et outbox ;
- traces distribuées ;
- alertes sur erreurs 5xx, échecs de paiement, retard de traitement, taux de connexion et anomalies de sécurité ;
- tableau de bord opérateur et runbooks d'incident.

### P1 — Déploiement et chaîne de livraison
- CI obligatoire : tests, lint, analyse de dépendances, Bandit, build et tests E2E ;
- staging séparé avec données synthétiques ;
- migrations backward-compatible et procédure de rollback ;
- secrets gérés côté serveur, rotation et interdiction des secrets dans les logs ;
- TLS, headers de sécurité, politique CORS restrictive et configuration cookie/token vérifiée ;
- contrôle de santé et arrêt gracieux des workers.

### P1 — Charge métier
Créer des tests de charge sur les opérations réelles : consultation de listes, inscriptions, appels de notes, saisie simultanée des présences, génération de bulletins, paiements, clôture de caisse et tableaux de bord. Mesurer p50/p95/p99, erreurs, verrous, connexions DB et consommation mémoire avec des volumes progressifs et des seuils définis avant le test.

## 7. Plan d'action priorisé

1. Terminer la campagne backend complète et corriger chaque échec reproductible.
2. Ajouter une suite E2E authentifiée à deux établissements avec comptes ADMIN, DIRECTION, TEACHER, PARENT, ACCOUNTANT et CASHIER.
3. Exécuter les scénarios complets d'inscription, année scolaire, classe, élève, enseignant, notes, délibération, bulletin, paiement et caisse.
4. Préparer le socle PostgreSQL et un plan de migration/réconciliation.
5. Remplacer le rate limiter local par un service partagé.
6. Ajouter observabilité, sauvegardes planifiées et exercice de restauration.
7. Faire un test de charge métier progressif, puis un audit de sécurité indépendant avant ouverture.

## 8. Conclusion

EduNova dispose d'une base fonctionnelle encourageante et de preuves solides sur plusieurs parcours. L'inscription, la connexion, les validations UI, les suites backend ciblées, le build et les protections anonymes ont été éprouvés.

**La décision de mise en production reste NO-GO.** Les échecs de la campagne backend complète doivent être diagnostiqués, l'isolation entre tenants authentifiés doit être démontrée de bout en bout, et la plateforme doit quitter SQLite pour une base de données de production adaptée à la concurrence. L'interface doit ensuite passer une recette métier réelle avec chaque profil, et pas uniquement des tests API.
