# Scénario B — redistribution minimale

## Critère de minimalité choisi

Minimiser le nombre de lignes de poids modifiées tout en gardant les poids entiers strictement positifs, 20 dimensions et un total égal à 100.

## Correction à une seule ligne

| # | Dimension | Poids publié | Poids candidat |
|---:|---|---:|---:|
| 1 | Vision/positionnement | 3 | 3 |
| 2 | Couverture fonctionnelle | 6 | 6 |
| 3 | Gestion académique | 7 | 7 |
| 4 | Admissions/élèves | 6 | 6 |
| 5 | Finance | 8 | 3 |
| 6 | RH | 5 | 5 |
| 7 | UX/UI | 6 | 6 |
| 8 | Workflows | 5 | 5 |
| 9 | Permissions | 6 | 6 |
| 10 | Portails | 4 | 4 |
| 11 | Architecture | 5 | 5 |
| 12 | Multi-tenancy | 7 | 7 |
| 13 | Sécurité | 7 | 7 |
| 14 | Intégrité données | 7 | 7 |
| 15 | Fiabilité | 5 | 5 |
| 16 | Offline | 4 | 4 |
| 17 | Mobile | 3 | 3 |
| 18 | Interopérabilité | 4 | 4 |
| 19 | Reporting | 3 | 3 |
| 20 | IA | 4 | 4 |
| **Total** |  | **105** | **100** |

La somme est arithmétiquement exacte; une seule dimension change, ce qui est le minimum possible puisque le total initial n'est pas 100. Aucun poids n'est inventé ou retiré d'une dimension absente.

## Limites et second choix plus équilibré

Cette solution n'est **pas neutre** : la finance perd 62,5 % de son poids, change fortement les priorités relatives et n'est pas recommandée comme choix produit automatique. Une redistribution plus équilibrée doit toucher au moins cinq lignes pour retirer 5 points tout en limitant chaque baisse à 1. Exemple possible, à arbitrer : Finance 8→7, Gestion académique 7→6, Admissions 6→5, Sécurité 7→6 et Intégrité données 7→6; 15 autres poids inchangés. Cette variante totalise 100 et reste un choix de priorité, pas une normalisation.

## Statut

Scénario minimal au sens du nombre de modifications, pas au sens de l'équité métier. Il devrait être rejeté si les responsables ne veulent pas déprioriser brutalement la finance. Une validation humaine doit comparer les effets sur les verdicts de dimensions avant toute adoption.
