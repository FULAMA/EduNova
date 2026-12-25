# Indicateur non additif — Personnalisation guidée et autonomie des établissements

**Statut : proposition à ratifier.** Indicateur transversal séparé du total principal. Il ne s’ajoute pas au score GTSE 20 dimensions et ne change aucun poids existant.

## Périmètre observé

Évaluer si un établissement autorisé peut configurer de façon guidée et sûre un besoin tenant-scoped, comprendre son effet, le prévisualiser, le publier selon droits, le réviser/récupérer et le maintenir compatible. L’indicateur concerne les capacités réellement démontrées pour un build/périmètre précis, pas une promesse générale de plateforme.

## Sous-critères et preuves

| Code | Critère observable | Preuve candidate |
|---|---|---|
| P1 | Autonomie et guidage | Utilisateur scolaire représentatif accomplit une tâche sans développeur; aide requise et issue consignées. |
| P2 | Facilité et accessibilité | Parcours clavier/mobile, compréhension, succès, temps et erreurs; seuils à ratifier. |
| P3 | Validation et garde-fous | Valeurs invalides refusées côté serveur, permission contrôlée, limites de schéma/types démontrées. |
| P4 | Prévisualisation | Aperçu déterministe/read-only, diff d’impact, aucune mutation de données métier/ledger avant publication. |
| P5 | Version, réversibilité et compatibilité | Versions monotones, nouvelle version pour corriger, export/reprise documentés, dry-run de compatibilité et stratégie post-release vérifiés. |
| P6 | Auditabilité | Acteur, tenant, version, date, approbation et résultat retraçables sans exposition excessive. |
| P7 | Isolation multi-tenant | Tests adversariaux pour lecture, écriture, preview, export et références croisées; aucun accès inter-tenant. |

Les preuves se réfèrent à leur dimension principale (ex. isolation vers Multi-tenancy); le présent indicateur décrit le parcours de personnalisation et n’ajoute pas une seconde attribution des mêmes points. Une preuve croisée est un lien, pas un crédit supplémentaire.

## Règle d’agrégation proposée

Noter P1 à P7 séparément avec les niveaux 0–5 de `02-maturity-rubric.md`. Le niveau global de l’indicateur est le **minimum** des sept niveaux, jamais une moyenne; cette règle empêche qu’une excellente prévisualisation compense une isolation non prouvée. Si l’un des sept critères n’a pas de preuve suffisante, le résultat global est `NOT_SCORED` jusqu’à preuve ou décision formelle de non-applicabilité. Une exclusion de sous-critère doit être justifiée et ratifiée avant notation; aucune exclusion n’est présumée ici.

## Niveaux proposés

| Niveau | Ancrage |
|---:|---|
| 0 | Une recherche bornée prouve qu’aucune tâche/configuration admissible n’est disponible; l’absence de preuve seule est NOT_SCORED. |
| 1 | Documentation de la configuration et de son effet, sans capacité exécutable prouvée. |
| 2 | Au moins un réglage de tenant est implémenté statiquement et typé; sécurité, UX et exécution non démontrées. |
| 3 | Scénarios reproductibles couvrent P1–P7 applicables en environnement isolé; les résultats sont enregistrés et aucun test critique applicable n’échoue. |
| 4 | Profils d’école représentatifs réussissent une UAT signée couvrant la tâche, prévisualisation, permissions, publication, correction/récupération et compréhension; autorité de signature définie. |
| 5 | Usage réel mesuré sur plusieurs établissements et versions, avec dénominateurs, période, adoption, erreurs, incidents, compatibilité et reprise; nombre de tenants/releases à ratifier. |

La promotion exige les niveaux précédents. Ce sont des ancrages proposés, pas une échelle adoptée. Le mot « plusieurs » au niveau 5 n’est pas une valeur numérique approuvée; la proposition historique de deux établissements/deux versions n’est pas automatiquement ratifiée.

## Scénarios minimaux à concevoir avant notation

1. Créer/modifier une configuration permise; champ invalide ou valeur hors schéma refusée.
2. Simuler une modification à effet métier; preview ne change ni DB ni historique.
3. L’approbateur voit diff et portée; changer la candidate invalide l’approbation.
4. Publier avec permission; vérifier audit et version d’effet.
5. Révoquer l’accès en concurrence avec publication; aucune écriture non autorisée.
6. Ouvrir une ressource d’un autre tenant depuis écran, API, référence et export; refus opaque.
7. Restaurer/compatibiliser une configuration versionnée dans une copie jetable; aucun retour destructif sur l’historique.
8. Un utilisateur novice termine le parcours au clavier et sur mobile; observations mesurées.

## Limites et anti-double-compte

L’indicateur ne prouve pas l’exactitude métier d’une politique académique ou financière, la conformité légale, l’absence générale de défaut, ni une aptitude production à partir d’un test documentaire. Personnalisation croise UX, workflows, permissions, multi-tenant, sécurité, intégrité, fiabilité, offline et interopérabilité. Une seule dimension primaire possède les points pour chaque résultat; les blocages critiques restent des portes séparées. L’indicateur est reporté à part sous la forme `0–5 / niveau`, avec preuves et couverture, jamais ajouté au total primaire.
