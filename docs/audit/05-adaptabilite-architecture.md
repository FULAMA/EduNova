# Phase 5 — Adaptabilité, architecture cible et évolutivité

Date : 2026-12-14.

## 1. Ce que le code permet déjà

- [LU] Le tenant est une frontière métier présente dans les use cases et repositories ; les contrôles HTTP valident l'adhésion au tenant actif.
- [LU] Les rôles sont portés par les memberships, permettant des rôles différents par établissement.
- [LU] Les années, périodes, calendriers, classes, matières, options, affectations et cycles de vie sont modélisés en entités/use cases.
- [LU] Les montants sont représentés avec Decimal et les devises déclarées sont limitées à USD et CDF.
- [LU] Les audiences d'annonces et plusieurs statuts métier sont des enums fermés.
- [LU] Les migrations sont numérotées et exécutées par un runner central.
- [LU] Les intégrations sont organisées en adaptateurs et interfaces, mais leur exécution réelle n'a pas été prouvée.
- [LU] Une conception offline-first et une application Flutter sont présentes en documentation/répertoire ; la synchronisation n'est pas validée.

## 2. Limites d'adaptabilité

| Axe | État | Risque | Recommandation |
|---|---|---|---|
| Pays / réglementation | Adaptation RDC principalement supposée ; pas de couche pays/règles légales identifiée | Difficile de réutiliser l'ERP dans d'autres pays ou systèmes éducatifs | Introduire un pack pays/version réglementaire, règles d'évaluation, calendriers et documents configurables |
| Cycles scolaires | Structures académiques configurables, mais nomenclature et modèles nationaux à valider | Les établissements ont des cycles, options et maximas différents | Modèle de cycle/grade/section avec templates par pays et établissement |
| Devises | Enum USD/CDF | Impossible d'activer une autre devise sans modification de code | Table Currency + précision/arrondi et politiques de conversion |
| Langues | UI majoritairement française dans les écrans lus ; i18n non prouvée | Barrière à l'expansion régionale et aux langues locales | Internationalisation complète, traduction gérée et fallback |
| Rôles / permissions | Ensemble de rôles prédéfini et fonctions de contrôle | Nouveaux métiers et établissements nécessitent des changements code | Permissions atomiques et rôles composables, politiques par tenant |
| Modules | Modules et routes couplés dans ApplicationContainer/app.py | Ajouter/retirer un module ou déployer indépendamment devient difficile | Registre de modules, feature flags tenant, frontières de contrats |
| Multi-campus | Tenant et entités académiques, mais pas de concept campus/branch prouvé dans le code lu | Complexes scolaires et réseaux d'établissements mal représentés | Ajouter campus_id comme dimension explicite, héritage de configuration et rapports consolidés |
| Intégrations | Adaptateurs multiples dans le container | Couplage configuration et difficulté à diagnostiquer un fournisseur en panne | Outbox, retries, webhook inbox, idempotence, health/status par intégration |
| Offline-first | Document de conception et mobile dir présent | Risque de perte ou conflit de données en réseau faible | Sync journal, versions, règles de conflit, chiffrement local et tests offline |
| Stockage / scaling | SQLite | Limites de concurrence et de déploiement multi-instance | Mesurer d'abord ; abstraction DB déjà amorcée ; plan PostgreSQL documenté |

## 3. Architecture cible recommandée

Ne pas réécrire l'application en microservices maintenant. Stabiliser un monolithe modulaire avec frontières strictes et contrats testés.

- **Core school** : tenant, campus, utilisateurs, memberships, élèves, responsables, années, classes, matières, enseignants.
- **Academic** : évaluations, notes, présence, délibérations, bulletins, progression, examens nationaux.
- **Finance** : catalogue, frais, factures, paiements, caisses, contre-écritures, rapprochements, exports.
- **Communication** : annonces, messages, notifications, préférences, consentement et suivi de livraison.
- **Platform** : plans, abonnements, quotas, facturation SaaS, support, onboarding, suspension, audit opérateur.
- **Optional modules** : RH/paie, bibliothèque, transport, cantine, internat, santé, e-learning.
- **Integration layer** : ports/adapters, événements versionnés, outbox/inbox, webhooks signés.
- **Experience layer** : web admin, enseignant, parent, élève ; application mobile ; API versionnée.

## 4. Principes non négociables

1. Tenant et campus résolus côté serveur ; aucun identifiant tenant fourni par le client ne devient une autorité.
2. Chaque écriture métier sensible est atomique, idempotente et auditée.
3. Les données financières utilisent Decimal/entiers mineurs, devise explicite et arrondis documentés.
4. Les notifications et intégrations sont asynchrones, avec outbox, retries bornés et DLQ.
5. Chaque module optionnel expose un contrat versionné et peut être activé par tenant sans casser le noyau.
6. Les données restent exportables ; sauvegarde et restauration sont testées.
7. Les migrations sont testées sur base vide et sur snapshots représentatifs ; pas de migration destructive sans stratégie.
8. L'offline doit être explicitement conçu comme une réplication à cohérence éventuelle, pas comme un cache implicite.

## 5. Décision

Conserver la Clean Architecture/DDD existante et la consolider. Priorité à l'architecture modulaire, à l'outbox, aux politiques tenant, à la plateforme SaaS et à l'abstraction des règles pays/devises. Une extraction microservice avant mesure de charge augmenterait le coût et la complexité sans preuve de bénéfice.
