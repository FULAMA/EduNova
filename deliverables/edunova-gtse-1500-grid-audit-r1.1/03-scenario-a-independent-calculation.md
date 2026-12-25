# Scénario A — calcul indépendant

## Calcul

Source, dans l'ordre des dimensions : 3, 6, 7, 6, 8, 5, 6, 5, 6, 4, 5, 7, 7, 7, 5, 4, 3, 4, 3, 4. Somme des poids bruts =105. Facteur=100/105=20/21.

| # | Dimension | Brut | Brut × 100/105 (6 décimales) | Centième affiché | Entier Hamilton |
|---:|---|---:|---:|---:|---:|
| 1 | Vision/positionnement | 3 | 2,857143 | 2,86 | 3 |
| 2 | Couverture fonctionnelle | 6 | 5,714286 | 5,71 | 6 |
| 3 | Gestion académique | 7 | 6,666667 | 6,67 | 6 |
| 4 | Admissions/élèves | 6 | 5,714286 | 5,71 | 6 |
| 5 | Finance | 8 | 7,619048 | 7,62 | 7 |
| 6 | RH | 5 | 4,761905 | 4,76 | 5 |
| 7 | UX/UI | 6 | 5,714286 | 5,71 | 6 |
| 8 | Workflows | 5 | 4,761905 | 4,76 | 5 |
| 9 | Permissions | 6 | 5,714286 | 5,71 | 6 |
| 10 | Portails | 4 | 3,809524 | 3,81 | 4 |
| 11 | Architecture | 5 | 4,761905 | 4,76 | 5 |
| 12 | Multi-tenancy | 7 | 6,666667 | 6,67 | 6 |
| 13 | Sécurité | 7 | 6,666667 | 6,67 | 6 |
| 14 | Intégrité données | 7 | 6,666667 | 6,67 | 6 |
| 15 | Fiabilité | 5 | 4,761905 | 4,76 | 5 |
| 16 | Offline | 4 | 3,809524 | 3,81 | 4 |
| 17 | Mobile | 3 | 2,857143 | 2,86 | 3 |
| 18 | Interopérabilité | 4 | 3,809524 | 3,81 | 4 |
| 19 | Reporting | 3 | 2,857143 | 2,86 | 3 |
| 20 | IA | 4 | 3,809524 | 3,81 | 4 |
| **Somme** |  | **105** | **100 exact avant arrondi** | **100,00** | **100** |

Les nombres à six décimales sont une présentation; les calculs sont exacts avec fractions de dénominateur 21. L'arrondi au centième « au plus proche, demi vers le haut » ne rencontre aucun cas exactement à 0,005; l'ordre de priorité des décimales n'affecte donc pas le résultat. La somme affichée vaut 100,00.

## Méthode des plus grands restes

Parties entières des exacts = 85; 15 points restent à répartir. Restes numérateurs modulo 105 :

- poids 3 : reste 90, dimensions 1, 17, 19 : 3 sièges;
- poids 4 : reste 85, dimensions 10, 16, 18, 20 : 4;
- poids 5 : reste 80, dimensions 6, 8, 11, 15 : 4;
- poids 6 : reste 75, dimensions 2, 4, 7, 9 : 4;
- poids 7 : reste 70, dimensions 3, 12, 13, 14 : 0.

15 sièges sont ainsi attribués sans devoir couper une égalité. Le bris d'égalité par identifiant ascendant est annoncé mais n'est pas utilisé pour ces données; R1/validate_grid.py utilise l'ordre de ligne, équivalent uniquement parce que la source actuelle est triée par ID.

## Exactitude, proportion et erreur de prose R1

Les décimales respectent proportionnellement le ratio original. Les entiers ne le conservent qu'approximativement. Les réductions entières sont exactement : Gestion académique 7→6; Finance 8→7; Multi-tenancy 7→6; Sécurité 7→6; Intégrité données 7→6. IA reste 4.

Constat R11-F02 : R1/03 affirme à tort IA 4→3. Son propre tableau affiche 4 et la somme entière 100; si cette prose était appliquée, la somme tomberait à 99. Gravité modérée, statut confirmé. Recommandation : erratum append-only dans une future version, pas de réécriture de R1.

## Limites

Le facteur est mathématiquement valide, mais arrondir à deux décimales ne garantit pas une somme 100 dans tous jeux de poids; le validateur doit contrôler la somme chaque fois. Les poids normalisés ne sont qu'un scénario candidat.
