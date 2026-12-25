# Scénario A — normalisation proportionnelle

## Formule

Pour chaque dimension i, poids décimal = poids publié i × 100 / 105. La somme exacte des valeurs avant arrondi est 100. Le facteur de normalisation est 100/105 = 20/21 = 0,952380952380952….

Règle d'arrondi décimale : arrondi au centième le plus proche, demi vers le haut. Dans ce cas, la somme des poids publiés à deux décimales est exactement 100,00. Pour une version entière, appliquer la méthode des plus grands restes : prendre la partie entière de chaque valeur exacte, puis distribuer les points restants par reste décroissant, égalités brisées par numéro de dimension croissant. Cette méthode produit un total entier exactement 100.

| # | Dimension | Poids brut | Poids décimal (2) | Poids entier (plus grand reste) |
|---:|---|---:|---:|---:|
| 1 | Vision/positionnement | 3 | 2,86 | 3 |
| 2 | Couverture fonctionnelle | 6 | 5,71 | 6 |
| 3 | Gestion académique | 7 | 6,67 | 6 |
| 4 | Admissions/élèves | 6 | 5,71 | 6 |
| 5 | Finance | 8 | 7,62 | 7 |
| 6 | RH | 5 | 4,76 | 5 |
| 7 | UX/UI | 6 | 5,71 | 6 |
| 8 | Workflows | 5 | 4,76 | 5 |
| 9 | Permissions | 6 | 5,71 | 6 |
| 10 | Portails | 4 | 3,81 | 4 |
| 11 | Architecture | 5 | 4,76 | 5 |
| 12 | Multi-tenancy | 7 | 6,67 | 6 |
| 13 | Sécurité | 7 | 6,67 | 6 |
| 14 | Intégrité données | 7 | 6,67 | 6 |
| 15 | Fiabilité | 5 | 4,76 | 5 |
| 16 | Offline | 4 | 3,81 | 4 |
| 17 | Mobile | 3 | 2,86 | 3 |
| 18 | Interopérabilité | 4 | 3,81 | 4 |
| 19 | Reporting | 3 | 2,86 | 3 |
| 20 | IA | 4 | 3,81 | 4 |
| **Total** |  | **105** | **100,00** | **100** |

## Conséquences

La normalisation maintient presque toutes les proportions; elle n'est pas neutre en valeurs absolues, car Finance passe de 8 à 7, quatre dimensions de 7 à 6 et IA de 4 à 3. Avec des points entiers et la règle déterministe, les écarts sont inévitables. Les poids décimaux évitent ces baisses discrètes, mais tout système qui veut un score entier par dimension doit décider si Hamilton, décimales ou autre règle s'applique.

## Statut

Calcul cohérent, recommandation technique candidate seulement. Il ne remplace pas le document source et n'est pas ratifié.
