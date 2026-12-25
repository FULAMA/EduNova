# Gouvernance et registre des risques

| ID | Gravité | Statut | Preuve / source | Conséquence | Recommandation |
|---|---|---|---|---|---|
| GOV-01 | Élevée | Confirmé | Trois scénarios proposent des répartitions différentes; ratification laissée en attente | Un score peut être présenté à tort comme décision officielle | Conserver chaque version comme proposition; approbation datée du propriétaire produit avant usage. |
| GOV-02 | Élevée | Confirmé | Critères avec zones de recouvrement, notamment sécurité/multi-tenant/intégrité | Double valorisation d’une même capacité | Définir frontières et preuves exclusives; registre des chevauchements. |
| GOV-03 | Élevée | Confirmé | Règles de maturité contradictoires sur le niveau 4 et le plafond 3 | Notation non reproductible entre évaluateurs | Arbitrer le sens du plafond et publier des critères d’entrée/sortie par niveau. |
| GOV-04 | Moyenne | Confirmé | A contient une erreur narrative sur IA; script ne vérifie pas tous les invariants textuels | Une valeur peut être correctement calculée mais mal communiquée | Revue éditoriale croisée et tests documentaires de cohérence. |
| GOV-05 | Élevée | Risque à traiter | Des scores pondérés permettent une compensation entre capacités | Un contrôle critique peut être noyé dans le total | Définir des portes bloquantes indépendantes du score. |
| GOV-06 | Moyenne | Risque à traiter | Historique comparé sous des poids potentiellement différents | Comparaisons temporelles trompeuses | Versionner grille, pondérations, barème et période d’effet; recalcul historique uniquement sur décision explicite. |
| GOV-07 | Moyenne | Non vérifié | Aucun protocole complet d’appel/contre-évaluation n’est établi dans les pièces examinées | Conflit d’intérêt ou contestation non résolue | Deux notateurs indépendants, conflits déclarés, adjudication et procédure d’appel. |
| GOV-08 | Moyenne | Risque à traiter | Niveaux d’évidence sans règle définitive de fraîcheur | Score conservé après régression | Fenêtre de validité et événement déclencheur de réévaluation. |

## Gouvernance minimale avant exploitation

1. Identifiant/version de grille, date d’effet, propriétaire et statut (brouillon/ratifiée/retirée).
2. Référentiel de définitions et registre d’évidence traçable par dimension.
3. Double notation indépendante et justification écrite des écarts.
4. Séparation des portes de sécurité, intégrité et isolation des totaux compensatoires.
5. Publication du taux de couverture et des `NOT_SCORED`.
6. Historique immuable des notes et procédure de correction/recours.
7. Ratification des poids et du barème par une personne habilitée avant toute communication comme score officiel.

## Limite

Ce registre est une recommandation d’audit documentaire. L’autorité, le processus et les seuils doivent être déterminés par la gouvernance EduNova.
