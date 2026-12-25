# Dépendances et feuille de route

## Horizon A — fondations indispensables

| Lot | Pourquoi ici | Dépendances | Gate de sortie |
|---|---|---|---|
| GOV-01 matrice des capacités | aucune publication avancée ne doit reposer sur un simple rôle d'écran | product/école/security, D1/D2 | RACI et tests allow/deny approuvés |
| EX-01 policy version liée | résultats/bulletins historiques sont critiques | décisions académiques, modèle data | non-rétroactivité et versions prouvées |
| EX-02 flux de frais | risque argent et reçu | finance/legal, idempotence, snapshot | preview + rapprochement exact |
| EX-03 modules custom limités | risque PII/mineurs, modèle sans version schema | classification/privacy, retention | ACL, migration, audit/isolement prouvés |
| GOV-02/03 audit et concurrence | restaurer sans écraser et bloquer race/revoke | compat DB, audit requirements | tests atomiques DB/API en disposable |
| DOC-01 correction de scoring | tout score/roadmap faussé par arithmétique actuelle | owner produit | tableau validé et total indépendant |

Horizon A ne promet pas de builders. Son objectif est que les capacités déjà offertes aient des invariants démontrés.

## Horizon B — autonomie établissement

| Lot | Justification | Dépendances |
|---|---|---|
| ARCH-02 previews domaine | admin peut mesurer effets sans développeur | EX-01/02, droits et datasets autorisés |
| UX-01 parcours setup et publication | réduire complexité quotidienne | décisions de publication, validation domaine |
| UX-02 explication d'impact | éviter un mauvais paramétrage par incompréhension | preview fiable, UAT |
| champs custom non sensibles | extension réelle en tenant sans fork | EX-03, export, sensibilité |
| GOV-02 restauration par nouvelle version | retour sûr après erreur | versions attachées aux opérations, retention ratifiée |

Horizon B n'est déclaré prêt qu'après tests API et navigateur, UAT multi-rôle et contrôle inter-tenant.

## Horizon C — avancé et différable

| Lot | Condition d'entrée |
|---|---|
| ARCH-01 compatibilité de config | au moins une configuration versionnée dont migration est requise et un flux release défini |
| ARCH-03 export/import | portabilité/offboarding requis, obligations de confidentialité ratifiées |
| Dashboard/report/document builders | demande récurrente démontrée et source de données approuvée |
| Workflow/notification builders | transitions stabilisées, idempotence/livraison/failure contract validés |
| API/webhook par tenant | clients partenaires identifiés, authentification/quotas/rotation/audit soutenus par ops |

## Chemin critique

Décisions métier/legal et modèle de permissions → preuve des versions appliquées et de l'historique → tests jetables multi-tenant/concurrence → preview → UX/UAT → seulement ensuite builders spécialisés. La grille de notation ne peut servir de gate quantitatif avant correction DOC-01.

## Premier lot candidat

Un lot de clarification de contrat puis tests isolés sur policy académique et frais, accompagné d'une matrice de permissions. Aucune migration ou grande plateforme. L'autorisation d'implémenter demeure une nouvelle décision CTO, après réception des résultats dynamiques.
