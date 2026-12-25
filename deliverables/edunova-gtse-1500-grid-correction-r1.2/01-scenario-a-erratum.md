# R1.2 — erratum documentaire du scénario A

## Référence et correction

Ce document corrige sans réécrire [R1/03 — Scénario A — normalisation proportionnelle](../edunova-gtse-1500-grid-correction-r1/03-scenario-a-proportional-normalization.md).

R1/03 affirme dans « Conséquences » que l’IA baisse de 4 à 3. Cette affirmation est fausse : la ligne IA du tableau donne 4 en poids brut et 4 en entier Hamilton. Le texte R1.1 confirme que les seules réductions entières sont Gestion académique 7→6, Finance 8→7, Multi-tenancy 7→6, Sécurité 7→6 et Intégrité données 7→6. IA reste à 4. Si l’on appliquait la baisse IA annoncée en prose en plus du tableau, la somme deviendrait 99.

## Distinguer les trois opérations

1. **Normalisation proportionnelle exacte.** Chaque poids brut `wᵢ` est multiplié par `100/105 = 20/21`. Avant affichage arrondi, les valeurs sont proportionnelles et leur somme vaut exactement 100.
2. **Arrondi d’affichage au centième.** Chaque valeur exacte est arrondie au centième, moitié vers le haut. Pour la source actuelle, les valeurs publiées totalisent 100,00. Cette propriété doit être vérifiée à chaque jeu de données; elle n’est pas garantie universellement par l’arrondi indépendant.
3. **Répartition en poids entiers par plus grands restes (Hamilton).** On prend d’abord les parties entières, puis on attribue les points restants selon les restes décroissants; les égalités sont départagées par identifiant croissant. Ce n’est pas l’arrondi ordinaire de chaque valeur.

## Exemple reproductible

Pour Finance, `8 × 100/105 = 800/105 = 7,619047…`, donc 7,62 au centième. Pour la version entière, la partie entière est 7, avec reste numérateur `800 mod 105 = 65`; les points restants sont attribués en comparant ce reste à ceux des autres dimensions. Finance reçoit 7, pas 8. Pour IA, `4 × 100/105 = 3,809523…`; Hamilton lui attribue 4. Le résultat entier complet totalise 100.

Les valeurs de poids demeurent celles de R1; cet erratum n’en change aucune et ne ratifie pas le scénario A.

## Statut

**Erratum proposé pour la documentation.** R1 reste historique et intact. Le choix d’une grille officielle et son adoption appartiennent à l’autorité institutionnelle compétente, qui n’est pas identifiée dans les sources disponibles.
