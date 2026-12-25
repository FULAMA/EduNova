# Recommandation CTO

## Correction mathématique indispensable

La grille historique a 20 dimensions uniques mais totalise 105. Tant que son propriétaire ne ratifie pas une version corrigée, elle ne peut pas être utilisée comme un score sur 100. La table complémentaire est incohérente avec cette source et ne doit pas être additionnée.

## Comparaison des scénarios

| Scénario | Méthode | Résultat | Conséquence principale | Avis CTO |
|---|---|---|---|---|
| A | Poids_i × 100/105; arrondi au centième, ou méthode des plus grands restes pour entiers | 100,00 décimal ou 100 entier | conserve le mieux les proportions d'origine; en entier, cinq poids de 7/8 baissent d'un point | candidat recommandé pour correction de total, pas ratifié |
| B | une seule ligne change : Finance 8→3 | 100 entier | minimum d'édition, mais baisse la finance de 62,5 % et modifie sa priorité relative | mathématiquement valide, déconseillé sans choix métier explicite |
| C | nouvelle allocation stratégique des 20 dimensions | 100 entier | renforce sécurité/tenants/intégrité/fiabilité/UX/offline; change de nombreuses priorités | candidat stratégique, doit être décidé par produit |

## Table complémentaire

Recommander « Personnalisation guidée et autonomie » comme indicateur transversal non additif de niveau 0–5, rapporté à côté du score principal. La capacité est déjà représentée dans plusieurs dimensions, donc une addition sans repondération créerait du double compte.

## Recommandation

Choisir le scénario A comme **base de discussion** pour la seule normalisation arithmétique, avec centièmes si l'outil le permet. Pour un score entier, la règle des plus grands restes est déterministe et contrôlée par le validateur. Choisir B seulement si les propriétaires métier assument le déclassement de la finance. Choisir C si la stratégie de risque est préférée à la continuité historique des poids.

Les lignes de scoring et les règles de preuve doivent être publiées dans une nouvelle version après approbation; ne pas remplacer les fichiers historiques, réévaluer les scores existants ni annoncer un score EduNova depuis cette mission.

## Ce qui doit être ratifié

1. La version de grille officielle et la règle décimale/entière.
2. Le statut non additif de l'indicateur de personnalisation ou, sinon, sa place dans une nouvelle grille primaire.
3. La précision des plafonds et des niveaux 0–5.
4. Le propriétaire, les validateurs et la date d'effet.

## Limites

La correction de la somme ne certifie aucune capacité produit. La sélection stratégique, la corrélation entre dimensions et les critères d'exploitation restent des décisions humaines. Le validateur est un contrôle de table documentaire et non un test logiciel de l'ERP.
