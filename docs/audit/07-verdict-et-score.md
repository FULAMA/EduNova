# Phase 7 — Verdict, score et risques prioritaires

Date : 2026-12-14.
Périmètre : code local, documentation, contrôles statiques et tests automatisés. Aucun audit d'infrastructure externe, pentest ou test de charge n'a été réalisé.

## Verdict exécutif

**EduNova est un ERP scolaire modulaire avec un noyau métier et technique crédible, mais pas encore une plateforme SaaS scolaire complète et industrialisée.**

Le produit a dépassé le stade de maquette : les modules d'identité, multi-tenant, élèves, structure académique, notes, délibérations, bulletins, présence et finances ont des routes API, use cases, persistance, contrôles d'accès et tests. La qualité du code est soutenue par 1 613 tests backend et 220 tests frontend réussis, MyPy/Ruff/Bandit/TypeScript propres.

Cependant, l'usage quotidien n'est pas couvert avec la même profondeur sur tous les rôles. L'enseignant n'a qu'un écran d'affectations ; le portail parent ne consomme pas encore toutes les données disponibles ; la saisie des présences reste centrée sur un élève ; l'emploi du temps, RH/paie et services scolaires ne sont pas identifiés ; les communications sont publiées mais leur livraison réelle n'est pas démontrée ; la gestion commerciale SaaS n'existe pas comme parcours opérationnel prouvé.

La décision recommandée est un **pilote limité et accompagné**, après correction du risque d'audience des annonces, suppression des scripts locaux pointant vers F:, vérification des dépendances et tests des parcours client prioritaires. Pas de lancement commercial autonome à grande échelle à ce stade.

## Score global : 64 / 100

| Axe | Poids | Score | Justification |
|---|---:|---:|---|
| Couverture métier et fonctionnelle | 30 | 18 | Noyau académique et financier présent ; plusieurs modules et parcours quotidiens incomplets ou absents. |
| UX et adoption | 20 | 10 | Interfaces connectées et testées ; portail parent/enseignant incomplets, opérations de masse insuffisantes. |
| Architecture et qualité technique | 20 | 17 | Clean Architecture/DDD, DI, migrations, 1 613 tests backend, 220 tests frontend, MyPy/Ruff/Bandit/TS passés. |
| Sécurité et intégrité des données | 15 | 12 | RBAC tenant, MFA, Argon2, idempotence, audit ; risque d'utilisation du rôle global dans annonces, rate limiter non distribué. |
| SaaS, exploitation et commercialisation | 15 | 7 | Multi-tenant applicatif existant ; plans, abonnement, quotas, backup/restore, observabilité et déploiement non démontrés. |
| **Total** | **100** | **64** | **Produit prometteur, pilote possible sous conditions, industrialisation non acquise.** |

Ce score mesure l'état du dépôt et des preuves disponibles ; il ne mesure pas la satisfaction de clients ni la disponibilité en production.

## Top 10 risques

| Rang | Risque | Gravité | Pourquoi |
|---:|---|---|---|
| 1 | Audience d'annonce basée sur `current_user.role` plutôt que membership | P1 | Visibilité incorrecte possible si rôle global et rôle tenant divergent. |
| 2 | SaaS commercial incomplet | P1 | Pas de parcours plans/abonnements/quotas/suspension/renouvellement/support opérateur. |
| 3 | Rate limiting non partagé | P1 | Limitation contournable entre workers/instances si déploiement multiprocessus. |
| 4 | Déploiement et sauvegarde non prouvés | P1 | Pas de preuve d'une restauration testée, de supervision ou de pipeline de déploiement. |
| 5 | Script backend avec chemin F: | P1 | Risque de démarrer la mauvaise copie ; incohérence directe avec le dépôt sur E:. |
| 6 | Portail enseignant incomplet | P1 | Absence d'outils de saisie et de suivi pédagogique dans l'écran lu. |
| 7 | Communications sans livraison démontrée | P1 | Les annonces publiées ne prouvent pas la remise aux parents/enseignants. |
| 8 | Absence d'emploi du temps et de services périphériques | P1 | Écart fonctionnel face aux attentes et concurrents RDC. |
| 9 | SQLite sans tests de charge / stratégie multi-instance | P1 | Risque de contention, disponibilité et sauvegarde en croissance. |
| 10 | Build / dépendances non complètement revalidés | P2 | Build évité pour préserver fichiers générés modifiés ; pip-audit courant non exécuté. |

## Conditions minimales avant pilote

1. Corriger TECH-01 et écrire un test de régression.
2. Corriger les scripts de démarrage pour qu'ils ciblent le dossier du dépôt courant, sans chemins absolus F:.
3. Synchroniser et auditer les dépendances avec pip-audit, puis conserver les résultats en CI.
4. Vérifier les parcours d'inscription, import, notes, délibérations, bulletin, paiements et accès parent avec données de test isolées.
5. Compléter le portail parent avec présence et finances, et livrer un premier workflow enseignant de saisie collective.
6. Tester export et restauration d'un tenant sur environnement isolé.
7. Documenter les limites du pilote : un seul worker, capacité et volumétrie connues, support humain, pas de Mobile Money tant que les webhooks ne sont pas testés.

## Décision

- **Autoriser :** pilote contrôlé avec une ou deux écoles partenaires, données de démonstration ou données réelles sous accord, accompagnement quotidien et sauvegardes vérifiées.
- **Ne pas autoriser encore :** onboarding autonome à grande échelle, promesse de disponibilité SLA, fonctionnement offline garanti, Mobile Money en production, conformité officielle de tous les bulletins sans validation institutionnelle.
