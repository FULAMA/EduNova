# Revue des règles de maturité et de preuve

## Échelle identifiée

La grille source décrit les niveaux 0 à 5 : non conçu; conçu/documenté; implémenté; testé de façon reproductible; validé métier avec signature; exploité en conditions réelles mesurées. La discipline proposée par R1 limite les documents seuls au niveau 1, le code statique au niveau 2, les tests techniques au niveau 3, l’acceptation métier au niveau 4 et l’exploitation mesurée au niveau 5.

## Contradiction à résoudre

R1 fixe aussi un plafond général de niveau 3 en l’absence de preuve de production. Cela contredit l’attribution possible du niveau 4 à une validation métier signée, qui peut légitimement précéder la production. Il faut choisir si le plafond vise seulement une affirmation de maturité globale « éprouvée en exploitation », ou s’il interdit réellement le niveau 4 préproduction. Le texte actuel ne permet pas de trancher.

## Règles à préciser

- Différencier niveau 0 et `NOT_SCORED`: absence d’implémentation prouvée n’est pas absence d’évaluation.
- Fixer les critères d’acceptation, la population et le seuil pour une validation UAT de niveau 4.
- Pour niveau 5, préciser fenêtre d’observation, seuils de disponibilité/erreurs, volumes, établissements, incidents et signataires.
- Fixer la fraîcheur des preuves et la façon de noter une capacité récemment régressée.
- Exiger un identifiant de preuve, date, version, tenant/périmètre, environnement, auteur et vérificateur.
- Distinguer test de composant, intégration, API, navigateur E2E et observation en production.
- Traiter les contrôles bloquants séparément : un total pondéré ne doit pas masquer un défaut critique.

## Méthode d’évaluation proposée

Deux évaluateurs indépendants notent chaque dimension avec le même barème et des preuves liées. Les écarts sont consignés et arbitrés par un troisième rôle identifié. Les déclarations d’intérêt sont inscrites. Les éléments non évaluables restent `NOT_SCORED`, avec couverture publiée séparément; aucune imputation silencieuse à zéro ou au niveau moyen. La procédure et les seuils exigent ratification humaine avant usage officiel.

## État

Le principe de score lié aux preuves est solide; l’échelle ne permet pas encore une notation reproductible complète. Aucune note réelle EduNova n’est attribuée dans cet audit.
