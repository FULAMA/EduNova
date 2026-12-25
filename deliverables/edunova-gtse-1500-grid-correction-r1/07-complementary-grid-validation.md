# Table complémentaire — reconstruction et articulation

## Table publiée reconstituée

Source : deliverables/edunova-gtse-1500-customization-audit/11-grille-notation-complementaire.md.

| Ligne publiée | Poids original affiché | Nouveau poids affiché | Variation |
|---|---:|---:|---:|
| Vision/positionnement | 3 | 2 | -1 |
| Couverture fonctionnelle | 6 | 5 | -1 |
| UX/UI | 6 | 5 | -1 |
| Architecture | 5 | 4 | -1 |
| Reporting | 3 | 2 | -1 |
| Personnalisation guidée et autonomie | 0 | 5 | +5 |
| Autres 15 dimensions | 77 | 77 | 0 |
| **Somme des lignes affichées hors total** | **100** | **100** | **0** |

La somme de ses lignes affichées fait bien 100; le défaut est que le sous-total source « autres 15 » est donné comme 77 alors que les poids de ces 15 dimensions donnent 82. Les cinq lignes ciblées donnent 23, donc le total source doit être 105. La table n'est pas réconciliée avec la grille qu'elle prétend compléter.

## Objectif et double comptage

Objectif annoncé : rendre l'autonomie de configuration visible dans l'évaluation. Elle croise directement des capacités déjà comptées en Vision, Couverture, UX/UI, Workflows, Permissions, Portails, Architecture, Multi-tenancy, Sécurité, Intégrité, Fiabilité, Offline, Interopérabilité et Reporting.

### Articulation recommandée en attendant ratification

**NON ADDITIF au score primaire.** Traiter Personnalisation guidée comme un indicateur transversal autonome de 0 à 5, affiché à côté du score principal et détaillé par preuves; ne pas ajouter ses points au total des 20 dimensions.

| Indicateur complémentaire | Échelle | Relation au score principal | Traitement |
|---|---:|---|---|
| Personnalisation guidée et autonomie | 0–5 niveaux de maturité | NON ADDITIF; recoupe UX, workflows, permissions, sécurité et domaines | affichage séparé jusqu'à décision produit de repondérer la grille primaire |

Si le propriétaire choisit plus tard d'en faire une dimension additive, il faut une nouvelle version de la grille primaire à somme 100, identifier les preuves non chevauchantes, approuver toutes les pondérations et conserver la version antérieure. Ne pas mélanger score sur 100 et score sur 105.

## Contrôle anti-double compte

Attribuer le résultat métier principal (par exemple publication de la configuration avec l'accès correct) à sa dimension propriétaire; l'indicateur complémentaire mesure la capacité de l'école à adapter de manière guidée, pas le même résultat une deuxième fois. Dans les rapports, mentionner une preuve partagée comme référence seulement sans la recalculer en points.
